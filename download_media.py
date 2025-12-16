#!/usr/bin/env python3
"""
手动触发媒体下载到 MinIO
将笔记的 cover_url 作为图片添加到 media 表并上传到 MinIO
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from sqlalchemy import select
from app.database import get_db_session
from app.models import Note, Media
from app.services.minio_client import get_minio_service
from app.services.crawler import get_crawler


async def download_and_upload_media():
    """下载并上传媒体到 MinIO"""
    
    print("开始处理媒体文件...")
    
    # 获取 MinIO 服务
    minio_service = get_minio_service()
    
    # 获取爬虫用于下载
    crawler = await get_crawler()
    await crawler.init_browser()
    
    async with get_db_session() as db:
        # 查询所有有 cover_url 但没有 media 记录的笔记
        result = await db.execute(
            select(Note).where(Note.cover_url.isnot(None))
        )
        notes = result.scalars().all()
        
        print(f"找到 {len(notes)} 个笔记需要处理")
        
        for note in notes:
            try:
                # 检查是否已有 media 记录
                media_result = await db.execute(
                    select(Media).where(Media.note_id == note.id)
                )
                existing_media = media_result.scalars().first()
                
                if existing_media and existing_media.upload_status == "uploaded":
                    print(f"[跳过] {note.xhs_note_id} 已有媒体")
                    continue
                
                if not existing_media:
                    # 创建 media 记录
                    media = Media(
                        note_id=note.id,
                        media_type="image",
                        media_index=0,
                        original_url=note.cover_url,
                        upload_status="pending"
                    )
                    db.add(media)
                    await db.flush()
                else:
                    media = existing_media
                
                # 下载图片
                print(f"[下载] {note.xhs_note_id}...")
                data = await crawler.download_media(note.cover_url)
                
                if data:
                    # 上传到 MinIO
                    bucket, key, url = minio_service.upload_image(
                        data,
                        note.xhs_note_id,
                        0
                    )
                    
                    # 更新 media 记录
                    media.minio_bucket = bucket
                    media.minio_object_key = key
                    media.minio_url = url
                    media.file_size = len(data)
                    media.upload_status = "uploaded"
                    
                    print(f"[成功] {note.xhs_note_id} -> {url}")
                else:
                    media.upload_status = "failed"
                    print(f"[失败] {note.xhs_note_id} 下载失败")
                
                await db.commit()
                
                # 简单延迟
                await asyncio.sleep(0.5)
                
            except Exception as e:
                print(f"[错误] {note.xhs_note_id}: {e}")
                await db.rollback()
                continue
    
    await crawler.close()
    print("\n处理完成!")


if __name__ == "__main__":
    asyncio.run(download_and_upload_media())
