#!/usr/bin/env python3
"""
手动测试完整的搜索+评论保存流程
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from sqlalchemy import select
from app.database import get_db_session
from app.models import Keyword, Note, Comment
from app.services.crawler import get_crawler


async def test_full_flow():
    """测试完整流程"""
    
    print("开始测试完整的搜索+评论保存流程...")
    print("=" * 50)
    
    crawler = await get_crawler()
    
    # 1. 搜索并获取评论
    results = await crawler.search_notes_with_comments(
        keyword="甜品",
        limit=3,
        comments_per_note=5
    )
    
    print(f"\n搜索结果: {len(results)} 个笔记")
    
    # 2. 保存到数据库
    async with get_db_session() as db:
        # 创建测试关键词
        keyword = Keyword(keyword="甜品测试", notes_limit=5, status="completed")
        db.add(keyword)
        await db.flush()
        
        saved_notes = 0
        saved_comments = 0
        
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
        print(f"\n保存完成: {saved_notes} 个笔记, {saved_comments} 条评论")
        
        # 验证
        result = await db.execute(select(Comment).limit(5))
        comments = result.scalars().all()
        print(f"\n数据库中的前5条评论:")
        for c in comments:
            print(f"  - [{c.author_name}]: {c.content[:30] if c.content else 'N/A'}...")
    
    await crawler.close()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_full_flow())
