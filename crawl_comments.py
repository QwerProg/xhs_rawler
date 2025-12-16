#!/usr/bin/env python3
"""
手动爬取评论并保存到数据库
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from sqlalchemy import select
from app.database import get_db_session
from app.models import Note, Comment
from app.services.crawler import get_crawler


async def crawl_comments():
    """爬取并保存评论"""
    
    print("开始爬取评论...")
    
    crawler = await get_crawler()
    await crawler.init_browser()
    
    async with get_db_session() as db:
        # 查询需要爬取评论的笔记（最多10条测试）
        result = await db.execute(
            select(Note)
            .where(Note.note_url.isnot(None))
            .order_by(Note.comments_count.desc())
            .limit(10)
        )
        notes = result.scalars().all()
        
        print(f"找到 {len(notes)} 个笔记需要爬取评论")
        
        for note in notes:
            try:
                # 检查是否已有评论
                comment_result = await db.execute(
                    select(Comment).where(Comment.note_id == note.id).limit(1)
                )
                if comment_result.scalar_one_or_none():
                    print(f"[跳过] {note.xhs_note_id} 已有评论")
                    continue
                
                print(f"\n[爬取] {note.xhs_note_id} - {note.note_url}")
                
                # 爬取评论
                comments_data = await crawler.get_note_comments(
                    note_url=note.note_url,
                    limit=20
                )
                
                print(f"找到 {len(comments_data)} 条评论")
                
                # 保存评论
                saved_count = 0
                for comment_data in comments_data:
                    try:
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
                        saved_count += 1
                    except Exception as e:
                        print(f"  保存评论失败: {e}")
                        continue
                
                await db.commit()
                print(f"[保存] {saved_count} 条评论")
                
                # 随机延迟
                await asyncio.sleep(3)
                
            except Exception as e:
                print(f"[错误] {note.xhs_note_id}: {e}")
                await db.rollback()
                continue
    
    await crawler.close()
    print("\n爬取完成!")


if __name__ == "__main__":
    asyncio.run(crawl_comments())
