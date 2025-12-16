#!/usr/bin/env python3
"""
测试自动上传功能
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from sqlalchemy import select
from app.database import get_db_session
from app.models import Keyword, Note, Comment, Media
from app.services.crawler import get_crawler
from app.services.minio_client import get_minio_service


async def test_auto_upload():
    """测试搜索+评论+图片自动上传"""
    
    print("测试自动上传功能...")
    print("=" * 50)
    
    crawler = await get_crawler()
    minio_service = get_minio_service()
    
    # 搜索
    results = await crawler.search_notes_with_comments(
        keyword="咖啡",
        limit=2,
        comments_per_note=3
    )
    
    print(f"\n搜索结果: {len(results)} 个笔记")
    
    async with get_db_session() as db:
        # 创建关键词
        keyword = Keyword(keyword="咖啡测试", notes_limit=5, status="completed")
        db.add(keyword)
        await db.flush()
        
        for note_data in results:
            # 保存笔记
            note = Note(
                xhs_note_id=note_data["xhs_note_id"],
                keyword_id=keyword.id,
                title=note_data.get("title", ""),
                author_name=note_data.get("author_name", ""),
                cover_url=note_data.get("cover_url", ""),
                note_url=note_data.get("note_url", ""),
                crawl_status="completed"
            )
            db.add(note)
            await db.flush()
            
            # 保存评论
            for comment_data in note_data.get("comments", []):
                comment = Comment(
                    xhs_comment_id=comment_data["xhs_comment_id"],
                    note_id=note.id,
                    content=comment_data.get("content", ""),
                    author_name=comment_data.get("author_name", ""),
                )
                db.add(comment)
            
            # 保存图片并自动上传
            images = note_data.get("images", [])
            print(f"\n处理笔记 {note_data['xhs_note_id']}: {len(images)} 张图片")
            
            for img_data in images:
                img_url = img_data.get("url")
                img_index = img_data.get("index", 0)
                
                if not img_url:
                    continue
                
                # 创建 media 记录
                media = Media(
                    note_id=note.id,
                    media_type="image",
                    media_index=img_index,
                    original_url=img_url,
                    upload_status="pending"
                )
                db.add(media)
                await db.flush()
                
                # 下载并上传
                print(f"  下载图片 {img_index}...")
                data = await crawler.download_media(img_url)
                
                if data:
                    bucket, key, url = minio_service.upload_image(
                        data,
                        note_data["xhs_note_id"],
                        img_index
                    )
                    media.minio_bucket = bucket
                    media.minio_object_key = key
                    media.minio_url = url
                    media.file_size = len(data)
                    media.upload_status = "uploaded"
                    print(f"  ✓ 上传成功: {url}")
                else:
                    media.upload_status = "failed"
                    print(f"  ✗ 下载失败")
        
        await db.commit()
        
        # 验证
        result = await db.execute(
            select(Media).where(Media.upload_status == "uploaded").order_by(Media.id.desc()).limit(5)
        )
        recent = result.scalars().all()
        print(f"\n\n最近上传的 {len(recent)} 张图片:")
        for m in recent:
            print(f"  - {m.minio_url}")
    
    await crawler.close()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_auto_upload())
