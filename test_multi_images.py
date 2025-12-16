#!/usr/bin/env python3
"""
测试多图提取功能
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from app.services.crawler import get_crawler


async def test_multi_images():
    """测试多图提取"""
    
    print("测试多图提取功能...")
    print("=" * 50)
    
    crawler = await get_crawler()
    
    # 搜索并获取所有图片
    results = await crawler.search_notes_with_comments(
        keyword="摄影",
        limit=2,  # 只测试2个笔记
        comments_per_note=3
    )
    
    print(f"\n获取到 {len(results)} 个笔记:")
    print("=" * 50)
    
    total_images = 0
    for i, note in enumerate(results):
        images = note.get("images", [])
        total_images += len(images)
        
        print(f"\n--- 笔记 {i+1}: {note.get('xhs_note_id')} ---")
        print(f"  标题: {note.get('title', 'N/A')[:30]}...")
        print(f"  评论: {len(note.get('comments', []))} 条")
        print(f"  图片: {len(images)} 张")
        
        for j, img in enumerate(images[:3]):  # 只显示前3张
            url = img.get("url", "N/A")[:50]
            print(f"    {j+1}. {url}...")
    
    print(f"\n\n总计: {len(results)} 笔记, {total_images} 张图片")
    
    await crawler.close()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_multi_images())
