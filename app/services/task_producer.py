"""
任务生产者服务
负责接收请求，创建任务到数据库
"""
import logging
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.mysql import insert

from app.models import Keyword, CrawlTask
from app.schemas import KeywordInput

logger = logging.getLogger(__name__)


class TaskProducer:
    """任务生产者"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def create_search_tasks(
        self,
        keywords: List[KeywordInput]
    ) -> tuple[int, List[int]]:
        """
        创建搜索任务
        
        Args:
            keywords: 关键词列表
            
        Returns:
            (创建的任务数, 关键词ID列表)
        """
        tasks_created = 0
        keyword_ids = []
        
        for kw_input in keywords:
            try:
                # 检查关键词是否存在
                result = await self.db.execute(
                    select(Keyword).where(Keyword.keyword == kw_input.keyword)
                )
                existing_keyword = result.scalar_one_or_none()
                
                if existing_keyword:
                    # 如果已存在且已完成，更新状态重新爬取
                    if existing_keyword.status in ("completed", "failed"):
                        existing_keyword.status = "pending"
                        existing_keyword.notes_limit = kw_input.limit
                        existing_keyword.notes_crawled = 0
                        existing_keyword.error_message = None
                        keyword = existing_keyword
                        logger.info(f"重置已存在的关键词: {kw_input.keyword}")
                    else:
                        # 如果正在处理中，跳过
                        keyword_ids.append(existing_keyword.id)
                        logger.info(f"关键词已在处理中: {kw_input.keyword}")
                        continue
                else:
                    # 创建新关键词
                    keyword = Keyword(
                        keyword=kw_input.keyword,
                        notes_limit=kw_input.limit,
                        status="pending"
                    )
                    self.db.add(keyword)
                    await self.db.flush()  # 获取ID
                    logger.info(f"创建新关键词: {kw_input.keyword}, id: {keyword.id}")
                
                keyword_ids.append(keyword.id)
                
                # 创建搜索任务
                task = CrawlTask(
                    task_type="search",
                    keyword_id=keyword.id,
                    target_url=None,
                    priority=10,  # 搜索任务优先级高
                    status="pending"
                )
                self.db.add(task)
                tasks_created += 1
                
            except Exception as e:
                logger.error(f"Error creating task for keyword {kw_input.keyword}: {e}")
                raise
        
        await self.db.commit()
        logger.info(f"Created {tasks_created} search tasks for {len(keywords)} keywords")
        
        return tasks_created, keyword_ids
    
    async def create_note_detail_task(
        self,
        keyword_id: int,
        note_id: int,
        note_url: str
    ) -> int:
        """
        创建笔记详情爬取任务
        
        Args:
            keyword_id: 关键词ID
            note_id: 笔记ID
            note_url: 笔记URL
            
        Returns:
            任务ID
        """
        task = CrawlTask(
            task_type="note_detail",
            keyword_id=keyword_id,
            note_id=note_id,
            target_url=note_url,
            priority=5,
            status="pending"
        )
        self.db.add(task)
        await self.db.flush()
        
        logger.info(f"创建笔记详情爬取任务: note_id={note_id}")
        return task.id
    
    async def create_comments_task(
        self,
        keyword_id: int,
        note_id: int,
        note_url: str,
        limit: int = 20
    ) -> int:
        """
        创建评论爬取任务
        
        Args:
            keyword_id: 关键词ID
            note_id: 笔记ID
            note_url: 笔记URL
            limit: 评论数量限制
            
        Returns:
            任务ID
        """
        task = CrawlTask(
            task_type="comments",
            keyword_id=keyword_id,
            note_id=note_id,
            target_url=note_url,
            extra_data={"limit": limit},
            priority=3,
            status="pending"
        )
        self.db.add(task)
        await self.db.flush()
        
        logger.info(f"Created comments task: note_id={note_id}")
        return task.id
    
    async def create_media_task(
        self,
        note_id: int,
        media_urls: List[dict]
    ) -> int:
        """
        创建媒体下载任务
        
        Args:
            note_id: 笔记ID
            media_urls: 媒体URL列表
            
        Returns:
            任务ID
        """
        task = CrawlTask(
            task_type="media",
            note_id=note_id,
            extra_data={"urls": media_urls},
            priority=1,
            status="pending"
        )
        self.db.add(task)
        await self.db.flush()
        
        logger.info(f"Created media task: note_id={note_id}, count={len(media_urls)}")
        return task.id
