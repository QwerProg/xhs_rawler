"""
任务消费者服务
后台轮询数据库，执行爬取任务
"""
import asyncio
import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db_session
from app.models import Keyword, CrawlTask, Note, Comment, Media
from app.services.crawler import XHSCrawler, get_crawler, close_crawler
from app.services.minio_client import get_minio_service
from app.services.task_producer import TaskProducer

logger = logging.getLogger(__name__)


class TaskConsumer:
    """任务消费者"""
    
    def __init__(self):
        self.running = False
        self.crawler: Optional[XHSCrawler] = None
        self._task: Optional[asyncio.Task] = None
    
    async def start(self):
        """启动消费者循环"""
        if self.running:
            logger.warning("Consumer already running")
            return
        
        self.running = True
        self._task = asyncio.create_task(self._consumer_loop())
        logger.info("Task consumer started")
    
    async def stop(self):
        """停止消费者"""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        if self.crawler:
            await self.crawler.close()
            self.crawler = None
        
        logger.info("Task consumer stopped")
    
    async def _consumer_loop(self):
        """消费者主循环"""
        logger.info("Consumer loop started")
        
        while self.running:
            try:
                # 轮询获取待处理任务
                task = await self._poll_pending_task()
                
                if task:
                    await self._process_task(task)
                else:
                    # 没有任务，等待后继续轮询
                    await asyncio.sleep(settings.CONSUMER_POLL_INTERVAL)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Consumer loop error: {e}")
                await asyncio.sleep(settings.CONSUMER_POLL_INTERVAL)
        
        logger.info("Consumer loop ended")
    
    async def _poll_pending_task(self) -> Optional[CrawlTask]:
        """
        轮询获取待处理任务
        使用 SELECT ... FOR UPDATE SKIP LOCKED 实现无锁并发
        """
        async with get_db_session() as db:
            try:
                # 使用行锁获取任务，避免多消费者竞争
                result = await db.execute(
                    select(CrawlTask)
                    .where(CrawlTask.status == "pending")
                    .where(CrawlTask.retry_count < CrawlTask.max_retries)
                    .order_by(CrawlTask.priority.desc(), CrawlTask.created_at)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                task = result.scalar_one_or_none()
                
                if task:
                    # 更新任务状态为处理中
                    task.status = "processing"
                    task.started_at = datetime.now()
                    await db.commit()
                    
                    # 刷新以确保获取最新数据
                    await db.refresh(task)
                    logger.info(f"Picked task: id={task.id}, type={task.task_type}")
                    return task
                    
            except Exception as e:
                logger.error(f"Poll task error: {e}")
                await db.rollback()
        
        return None
    
    async def _process_task(self, task: CrawlTask):
        """处理任务"""
        try:
            # 确保爬虫已初始化
            if not self.crawler:
                self.crawler = await get_crawler()
            
            if task.task_type == "search":
                await self._process_search_task(task)
            elif task.task_type == "note_detail":
                await self._process_detail_task(task)
            elif task.task_type == "comments":
                await self._process_comments_task(task)
            elif task.task_type == "media":
                await self._process_media_task(task)
            else:
                logger.warning(f"Unknown task type: {task.task_type}")
                await self._mark_task_failed(task.id, f"Unknown task type: {task.task_type}")
                
        except Exception as e:
            logger.error(f"Process task error: id={task.id}, error={e}")
            await self._mark_task_failed(task.id, str(e))
    
    async def _process_search_task(self, task: CrawlTask):
        """处理搜索任务（包含评论爬取）"""
        async with get_db_session() as db:
            try:
                # 获取关键词信息
                result = await db.execute(
                    select(Keyword).where(Keyword.id == task.keyword_id)
                )
                keyword = result.scalar_one_or_none()
                
                if not keyword:
                    await self._mark_task_failed(task.id, "Keyword not found")
                    return
                
                # 更新关键词状态
                keyword.status = "processing"
                await db.commit()
                
                # 使用新方法搜索笔记并同时获取评论
                notes_data = await self.crawler.search_notes_with_comments(
                    keyword=keyword.keyword,
                    limit=keyword.notes_limit,
                    comments_per_note=10  # 每个笔记获取10条评论
                )
                
                logger.info(f"Search found {len(notes_data)} notes with comments for: {keyword.keyword}")
                
                producer = TaskProducer(db)
                saved_comments_count = 0
                
                # 保存笔记、评论并创建后续任务
                for note_data in notes_data:
                    try:
                        # 检查笔记是否已存在
                        existing = await db.execute(
                            select(Note).where(Note.xhs_note_id == note_data["xhs_note_id"])
                        )
                        existing_note = existing.scalar_one_or_none()
                        
                        if existing_note:
                            # 更新关联的关键词
                            if existing_note.keyword_id != keyword.id:
                                existing_note.keyword_id = keyword.id
                            note = existing_note
                        else:
                            # 创建新笔记
                            note = Note(
                                xhs_note_id=note_data["xhs_note_id"],
                                keyword_id=keyword.id,
                                title=note_data.get("title"),
                                author_name=note_data.get("author_name"),
                                likes_count=note_data.get("likes_count", 0),
                                cover_url=note_data.get("cover_url"),
                                note_url=note_data.get("note_url"),
                                note_type=note_data.get("note_type", "image"),
                                crawl_status="pending"
                            )
                            db.add(note)
                            await db.flush()
                        
                        # 保存评论（如果有）
                        comments = note_data.get("comments", [])
                        for comment_data in comments:
                            try:
                                # 检查评论是否已存在
                                existing_comment = await db.execute(
                                    select(Comment).where(
                                        Comment.xhs_comment_id == comment_data["xhs_comment_id"],
                                        Comment.note_id == note.id
                                    )
                                )
                                if existing_comment.scalar_one_or_none():
                                    continue
                                
                                comment = Comment(
                                    xhs_comment_id=comment_data["xhs_comment_id"],
                                    note_id=note.id,
                                    content=comment_data.get("content"),
                                    author_name=comment_data.get("author_name"),
                                    author_id=comment_data.get("author_id"),
                                    author_avatar=comment_data.get("author_avatar"),
                                    likes_count=comment_data.get("likes_count", 0),
                                    reply_count=comment_data.get("reply_count", 0),
                                )
                                db.add(comment)
                                saved_comments_count += 1
                            except Exception as e:
                                logger.warning(f"Save comment error: {e}")
                                continue
                        
                        # 保存所有图片到 media 表
                        images = note_data.get("images", [])
                        
                        # 如果没有 images 列表，至少保存 cover_url
                        if not images and note_data.get("cover_url"):
                            images = [{"index": 0, "url": note_data["cover_url"], "type": "image"}]
                        
                        saved_images = 0
                        for img_data in images:
                            img_url = img_data.get("url")
                            if not img_url:
                                continue
                            
                            # 检查是否已存在
                            existing_media = await db.execute(
                                select(Media).where(
                                    Media.note_id == note.id,
                                    Media.original_url == img_url
                                )
                            )
                            if not existing_media.scalar_one_or_none():
                                media = Media(
                                    note_id=note.id,
                                    media_type=img_data.get("type", "image"),
                                    media_index=img_data.get("index", 0),
                                    original_url=img_url,
                                    upload_status="pending"
                                )
                                db.add(media)
                                saved_images += 1
                        
                        if saved_images > 0:
                            await db.flush()
                            logger.info(f"Saved {saved_images} images for note {note_data['xhs_note_id']}")
                            
                            # 自动上传图片到 MinIO
                            await self._upload_note_images(note.id, note_data["xhs_note_id"], images, db)
                        
                        # 创建详情爬取任务
                        await producer.create_note_detail_task(
                            keyword_id=keyword.id,
                            note_id=note.id,
                            note_url=note_data.get("note_url")
                        )
                        
                    except Exception as e:
                        logger.error(f"Save note error: {e}")
                        continue
                
                # 更新关键词状态
                keyword.notes_crawled = len(notes_data)
                await db.commit()
                
                logger.info(f"Search completed: {len(notes_data)} notes, {saved_comments_count} comments saved")
                
                # 标记任务完成
                await self._mark_task_completed(task.id)
                
            except Exception as e:
                logger.error(f"Search task error: {e}")
                await db.rollback()
                await self._mark_task_failed(task.id, str(e))
    
    async def _process_detail_task(self, task: CrawlTask):
        """处理笔记详情任务"""
        async with get_db_session() as db:
            try:
                # 获取笔记
                result = await db.execute(
                    select(Note).where(Note.id == task.note_id)
                )
                note = result.scalar_one_or_none()
                
                if not note:
                    await self._mark_task_failed(task.id, "Note not found")
                    return
                
                # 获取笔记详情
                detail = await self.crawler.get_note_detail(task.target_url)
                
                if not detail:
                    await self._mark_task_failed(task.id, "Failed to get note detail")
                    return
                
                # 更新笔记信息
                note.title = detail.get("title") or note.title
                note.content = detail.get("content")
                note.author_name = detail.get("author_name") or note.author_name
                note.author_id = detail.get("author_id")
                note.author_avatar = detail.get("author_avatar")
                note.likes_count = detail.get("likes_count", 0)
                note.collects_count = detail.get("collects_count", 0)
                note.comments_count = detail.get("comments_count", 0)
                note.share_count = detail.get("share_count", 0)
                note.publish_time = detail.get("publish_time")
                note.note_type = detail.get("note_type", "image")
                note.crawl_status = "detail_done"
                
                # 保存图片信息
                images = detail.get("images", [])
                for img_data in images:
                    media = Media(
                        note_id=note.id,
                        media_type="image",
                        media_index=img_data.get("index", 0),
                        original_url=img_data.get("url"),
                        upload_status="pending"
                    )
                    db.add(media)
                
                # 保存视频信息
                video_url = detail.get("video_url")
                if video_url:
                    media = Media(
                        note_id=note.id,
                        media_type="video",
                        media_index=0,
                        original_url=video_url,
                        upload_status="pending"
                    )
                    db.add(media)
                
                await db.commit()
                
                # 创建评论爬取任务
                producer = TaskProducer(db)
                await producer.create_comments_task(
                    keyword_id=task.keyword_id,
                    note_id=note.id,
                    note_url=task.target_url,
                    limit=settings.CRAWL_COMMENTS_LIMIT
                )
                
                # 创建媒体下载任务
                media_urls = []
                for img_data in images:
                    media_urls.append({
                        "url": img_data.get("url"),
                        "type": "image",
                        "index": img_data.get("index", 0)
                    })
                if video_url:
                    media_urls.append({
                        "url": video_url,
                        "type": "video",
                        "index": 0
                    })
                
                if media_urls:
                    await producer.create_media_task(note.id, media_urls)
                
                await db.commit()
                
                # 标记任务完成
                await self._mark_task_completed(task.id)
                
            except Exception as e:
                logger.error(f"Detail task error: {e}")
                await db.rollback()
                await self._mark_task_failed(task.id, str(e))
    
    async def _process_comments_task(self, task: CrawlTask):
        """处理评论爬取任务"""
        async with get_db_session() as db:
            try:
                # 获取笔记
                result = await db.execute(
                    select(Note).where(Note.id == task.note_id)
                )
                note = result.scalar_one_or_none()
                
                if not note:
                    await self._mark_task_failed(task.id, "Note not found")
                    return
                
                # 获取评论数量限制
                limit = settings.CRAWL_COMMENTS_LIMIT
                if task.extra_data and "limit" in task.extra_data:
                    limit = task.extra_data["limit"]
                
                # 获取评论
                comments_data = await self.crawler.get_note_comments(
                    note_url=task.target_url,
                    limit=limit
                )
                
                logger.info(f"Got {len(comments_data)} comments for note: {note.xhs_note_id}")
                
                # 保存评论
                for comment_data in comments_data:
                    try:
                        # 检查评论是否已存在
                        existing = await db.execute(
                            select(Comment).where(
                                Comment.xhs_comment_id == comment_data["xhs_comment_id"],
                                Comment.note_id == note.id
                            )
                        )
                        if existing.scalar_one_or_none():
                            continue
                        
                        comment = Comment(
                            xhs_comment_id=comment_data["xhs_comment_id"],
                            note_id=note.id,
                            content=comment_data.get("content"),
                            author_name=comment_data.get("author_name"),
                            author_id=comment_data.get("author_id"),
                            author_avatar=comment_data.get("author_avatar"),
                            likes_count=comment_data.get("likes_count", 0),
                            reply_count=comment_data.get("reply_count", 0),
                            comment_time=comment_data.get("comment_time")
                        )
                        db.add(comment)
                        
                    except Exception as e:
                        logger.warning(f"Save comment error: {e}")
                        continue
                
                # 更新笔记状态
                note.crawl_status = "comments_done"
                await db.commit()
                
                # 标记任务完成
                await self._mark_task_completed(task.id)
                
                # 检查是否所有任务完成，更新关键词状态
                await self._check_keyword_completion(task.keyword_id, db)
                
            except Exception as e:
                logger.error(f"Comments task error: {e}")
                await db.rollback()
                await self._mark_task_failed(task.id, str(e))
    
    async def _process_media_task(self, task: CrawlTask):
        """处理媒体下载任务"""
        async with get_db_session() as db:
            try:
                # 获取笔记
                result = await db.execute(
                    select(Note).where(Note.id == task.note_id)
                )
                note = result.scalar_one_or_none()
                
                if not note:
                    await self._mark_task_failed(task.id, "Note not found")
                    return
                
                # 获取MinIO服务
                minio_service = get_minio_service()
                
                # 获取笔记的媒体记录
                media_result = await db.execute(
                    select(Media).where(
                        Media.note_id == note.id,
                        Media.upload_status == "pending"
                    )
                )
                media_list = media_result.scalars().all()
                
                for media in media_list:
                    try:
                        if not media.original_url:
                            continue
                        
                        # 下载媒体
                        data = await self.crawler.download_media(media.original_url)
                        
                        if data:
                            # 上传到MinIO
                            if media.media_type == "image":
                                bucket, key, url = minio_service.upload_image(
                                    data,
                                    note.xhs_note_id,
                                    media.media_index
                                )
                            else:
                                bucket, key, url = minio_service.upload_video(
                                    data,
                                    note.xhs_note_id
                                )
                            
                            # 更新媒体记录
                            media.minio_bucket = bucket
                            media.minio_object_key = key
                            media.minio_url = url
                            media.file_size = len(data)
                            media.upload_status = "uploaded"
                            
                            logger.info(f"Uploaded media: {key}")
                        else:
                            media.upload_status = "failed"
                            
                    except Exception as e:
                        logger.error(f"Upload media error: {e}")
                        media.upload_status = "failed"
                
                # 更新笔记状态
                note.crawl_status = "completed"
                await db.commit()
                
                # 标记任务完成
                await self._mark_task_completed(task.id)
                
            except Exception as e:
                logger.error(f"Media task error: {e}")
                await db.rollback()
                await self._mark_task_failed(task.id, str(e))
    
    async def _mark_task_completed(self, task_id: int):
        """标记任务完成"""
        async with get_db_session() as db:
            await db.execute(
                update(CrawlTask)
                .where(CrawlTask.id == task_id)
                .values(
                    status="completed",
                    completed_at=datetime.now()
                )
            )
            await db.commit()
            logger.info(f"Task completed: id={task_id}")
    
    async def _mark_task_failed(self, task_id: int, error_message: str):
        """标记任务失败"""
        async with get_db_session() as db:
            result = await db.execute(
                select(CrawlTask).where(CrawlTask.id == task_id)
            )
            task = result.scalar_one_or_none()
            
            if task:
                task.retry_count += 1
                task.error_message = error_message
                
                if task.retry_count >= task.max_retries:
                    task.status = "failed"
                    logger.warning(f"Task failed permanently: id={task_id}, error={error_message}")
                else:
                    task.status = "pending"  # 重新放回队列
                    logger.info(f"Task will retry: id={task_id}, retry={task.retry_count}")
                
                await db.commit()
    
    async def _check_keyword_completion(self, keyword_id: int, db: AsyncSession):
        """检查关键词是否完成所有任务"""
        try:
            # 检查是否还有未完成的任务
            result = await db.execute(
                select(CrawlTask)
                .where(CrawlTask.keyword_id == keyword_id)
                .where(CrawlTask.status.in_(["pending", "processing"]))
            )
            pending_tasks = result.scalars().all()
            
            if not pending_tasks:
                # 所有任务完成，更新关键词状态
                await db.execute(
                    update(Keyword)
                    .where(Keyword.id == keyword_id)
                    .values(status="completed")
                )
                await db.commit()
                logger.info(f"Keyword completed: id={keyword_id}")
                
        except Exception as e:
            logger.error(f"Check keyword completion error: {e}")
    
    async def _upload_note_images(self, note_id: int, xhs_note_id: str, images: list, db: AsyncSession):
        """
        下载并上传图片到 MinIO
        
        Args:
            note_id: 数据库中的笔记ID
            xhs_note_id: 小红书笔记ID
            images: 图片列表
            db: 数据库会话
        """
        try:
            minio_service = get_minio_service()
            
            for img_data in images:
                img_url = img_data.get("url")
                img_index = img_data.get("index", 0)
                
                if not img_url:
                    continue
                
                try:
                    # 下载图片
                    data = await self.crawler.download_media(img_url)
                    
                    if data:
                        # 上传到 MinIO
                        bucket, key, url = minio_service.upload_image(
                            data,
                            xhs_note_id,
                            img_index
                        )
                        
                        # 更新 media 记录
                        await db.execute(
                            update(Media)
                            .where(
                                Media.note_id == note_id,
                                Media.original_url == img_url
                            )
                            .values(
                                minio_bucket=bucket,
                                minio_object_key=key,
                                minio_url=url,
                                file_size=len(data),
                                upload_status="uploaded"
                            )
                        )
                        logger.info(f"Uploaded image {img_index} for {xhs_note_id} -> {url}")
                    else:
                        # 标记为失败
                        await db.execute(
                            update(Media)
                            .where(
                                Media.note_id == note_id,
                                Media.original_url == img_url
                            )
                            .values(upload_status="failed")
                        )
                        logger.warning(f"Failed to download image {img_index} for {xhs_note_id}")
                    
                    # 简短延迟避免请求过快
                    await asyncio.sleep(0.3)
                    
                except Exception as e:
                    logger.warning(f"Upload image error: {xhs_note_id}/{img_index}: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Upload note images error: {xhs_note_id}: {e}")


# 全局消费者实例
_consumer: Optional[TaskConsumer] = None


def get_task_consumer() -> TaskConsumer:
    """获取任务消费者单例"""
    global _consumer
    if _consumer is None:
        _consumer = TaskConsumer()
    return _consumer


async def start_consumer():
    """启动消费者"""
    consumer = get_task_consumer()
    await consumer.start()


async def stop_consumer():
    """停止消费者"""
    global _consumer
    if _consumer:
        await _consumer.stop()
        _consumer = None
