#!/usr/bin/env python3
"""
完整测试：搜索 + 评论 + 图片保存
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from sqlalchemy import select
from app.database import get_db_session
from app.models import Keyword, Note, Comment, Media
from app.services.crawler import get_crawler


async def test_full_with_media():
    """测试完整流程包含图片"""
    
    print("开始完整测试（搜索 + 评论 + 图片）...")
    print("=" * 50)
    
    crawler = await get_crawler()
    
    # 1. 搜索并获取评论
    results = await crawler.search_notes_with_comments(
        keyword="下午茶",
        limit=3,
        comments_per_note=5
    )
    
    print(f"\n搜索结果: {len(results)} 个笔记")
    
    # 2. 保存到数据库
    async with get_db_session() as db:
        # 创建测试关键词
        keyword = Keyword(keyword="下午茶测试", notes_limit=5, status="completed")
        db.add(keyword)
        await db.flush()
        
        saved_notes = 0
        saved_comments = 0
        saved_media = 0
        
        for note_data in results:
            # 保存笔记
            note = Note(
                xhs_note_id=note_data["xhs_note_id"],
                keyword_id=keyword.id,
                title=note_data.get("title", ""),
                author_name=note_data.get("author_name", ""),
                likes_count=note_data.get("likes_count", 0),
                cover_url=note_data.get("cover_url", ""),
                note_url=note_data.get("note_url", ""),
                crawl_status="completed"
            )
            db.add(note)
            await db.flush()
            saved_notes += 1
            
            # 保存封面图到 media 表
            cover_url = note_data.get("cover_url")
            if cover_url:
                media = Media(
                    note_id=note.id,
                    media_type="image",
                    media_index=0,
                    original_url=cover_url,
                    upload_status="pending"
                )
                db.add(media)
                saved_media += 1
            
            # 保存评论
            for comment_data in note_data.get("comments", []):
                comment = Comment(
                    xhs_comment_id=comment_data["xhs_comment_id"],
                    note_id=note.id,
                    content=comment_data.get("content", ""),
                    author_name=comment_data.get("author_name", ""),
                    author_id=comment_data.get("author_id", ""),
                    author_avatar=comment_data.get("author_avatar", ""),
                    likes_count=comment_data.get("likes_count", 0),
                    reply_count=comment_data.get("reply_count", 0),
                )
                db.add(comment)
                saved_comments += 1
        
        await db.commit()
        print(f"\n保存完成:")
        print(f"  - 笔记: {saved_notes}")
        print(f"  - 评论: {saved_comments}")
        print(f"  - 图片(pending): {saved_media}")
        
        # 验证 media 表
        result = await db.execute(
            select(Media).where(Media.upload_status == "pending").limit(5)
        )
        pending_media = result.scalars().all()
        print(f"\n待上传的图片:")
        for m in pending_media[:3]:
            url = m.original_url[:60] + "..." if m.original_url else "N/A"
            print(f"  - Note {m.note_id}: {url}")
    
    await crawler.close()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_full_with_media())
