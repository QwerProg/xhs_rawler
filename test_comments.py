#!/usr/bin/env python3
"""
手动测试评论爬取 - 使用 API 拦截方式
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from app.services.crawler import get_crawler


async def test_comments():
    """测试评论爬取"""
    
    print("开始测试评论爬取...")
    
    crawler = await get_crawler()
    await crawler.init_browser()
    
    # 测试URL
    note_url = "https://www.xiaohongshu.com/explore/687b72120000000017030614"
    
    print(f"\n测试URL: {note_url}")
    print("等待页面加载和API响应...")
    
    try:
        comments = await crawler.get_note_comments(note_url, limit=20)
        
        print(f"\n获取到 {len(comments)} 条评论:")
        for i, comment in enumerate(comments[:5]):
            print(f"\n--- 评论 {i+1} ---")
            print(f"  作者: {comment.get('author_name', 'N/A')}")
            print(f"  内容: {comment.get('content', 'N/A')[:50]}...")
            print(f"  点赞: {comment.get('likes_count', 0)}")
            
    except Exception as e:
        print(f"错误: {e}")
    
    await crawler.close()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_comments())
