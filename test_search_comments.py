#!/usr/bin/env python3
"""
测试新的搜索+评论一体化方法
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from app.services.crawler import get_crawler


async def test_search_with_comments():
    """测试搜索并获取评论"""
    
    print("开始测试搜索+评论一体化方法...")
    print("=" * 50)
    
    crawler = await get_crawler()
    
    try:
        # 搜索并获取评论
        results = await crawler.search_notes_with_comments(
            keyword="美食",
            limit=3,  # 只测试3个笔记
            comments_per_note=5
        )
        
        print(f"\n\n获取到 {len(results)} 个笔记及其评论:")
        print("=" * 50)
        
        for i, note in enumerate(results):
            print(f"\n--- 笔记 {i+1} ---")
            print(f"  ID: {note.get('xhs_note_id')}")
            print(f"  标题: {note.get('title', 'N/A')[:30]}...")
            print(f"  点赞: {note.get('likes_count', 0)}")
            print(f"  评论数: {len(note.get('comments', []))}")
            
            comments = note.get('comments', [])
            if comments:
                print(f"  前2条评论:")
                for j, comment in enumerate(comments[:2]):
                    content = comment.get('content', 'N/A')[:40]
                    author = comment.get('author_name', 'N/A')
                    print(f"    {j+1}. [{author}]: {content}...")
            else:
                print(f"  (无评论)")
        
        # 统计
        total_comments = sum(len(n.get('comments', [])) for n in results)
        print(f"\n总计: {len(results)} 个笔记, {total_comments} 条评论")
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
    
    await crawler.close()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_search_with_comments())
