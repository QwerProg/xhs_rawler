#!/usr/bin/env python3
"""
调试脚本 - 检查小红书评论区DOM结构
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from app.services.crawler import get_crawler


async def debug_page():
    """打开页面并保存HTML"""
    
    crawler = await get_crawler()
    await crawler.init_browser()
    
    note_url = "https://www.xiaohongshu.com/explore/687b72120000000017030614"
    
    print(f"打开页面: {note_url}")
    await crawler.page.goto(note_url, wait_until="domcontentloaded", timeout=60000)
    
    # 等待页面加载
    await asyncio.sleep(5)
    
    # 滚动页面加载评论
    for i in range(3):
        await crawler.page.evaluate("window.scrollBy(0, window.innerHeight)")
        await asyncio.sleep(1)
        print(f"滚动 {i+1}/3")
    
    # 获取页面HTML
    html = await crawler.page.content()
    
    # 保存HTML到文件
    with open('/Users/Chapman/xhs_rawler/debug_page.html', 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"\n页面HTML已保存到: debug_page.html")
    print(f"HTML长度: {len(html)} 字符")
    
    # 搜索评论相关的class
    import re
    comment_classes = re.findall(r'class="[^"]*comment[^"]*"', html, re.IGNORECASE)
    unique_classes = list(set(comment_classes))[:20]
    
    print(f"\n发现的评论相关class:")
    for cls in unique_classes:
        print(f"  {cls}")
    
    # 尝试不同的选择器
    test_selectors = [
        '[class*="comment"]',
        '[class*="Comment"]',
        '[class*="comments"]',
        '[class*="note-comment"]',
        '[class*="reply"]',
    ]
    
    print(f"\n测试选择器:")
    for selector in test_selectors:
        try:
            elements = await crawler.page.query_selector_all(selector)
            if elements:
                print(f"  ✓ {selector}: 找到 {len(elements)} 个元素")
            else:
                print(f"  ✗ {selector}: 未找到")
        except Exception as e:
            print(f"  ✗ {selector}: 错误 - {e}")
    
    await crawler.close()


if __name__ == "__main__":
    asyncio.run(debug_page())
