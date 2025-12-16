#!/usr/bin/env python3
"""
使用可见浏览器测试评论爬取（用于调试）
"""
import asyncio
import re
import json

from playwright.async_api import async_playwright


async def test_with_visible_browser():
    """使用可见浏览器测试"""
    
    print("启动可见浏览器...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        
        # 加载Cookie
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        )
        
        # 加载cookie
        try:
            with open('/Users/Chapman/xhs_rawler/cookies.json', 'r') as f:
                cookies = json.load(f)
            await context.add_cookies(cookies)
            print(f"加载了 {len(cookies)} 个Cookie")
        except Exception as e:
            print(f"加载Cookie失败: {e}")
        
        page = await context.new_page()
        
        api_comments = []
        
        # 监听所有请求
        async def handle_response(response):
            nonlocal api_comments
            try:
                url = response.url
                if "comment" in url.lower():
                    print(f"[API] 评论相关请求: {url[:100]}...")
                    try:
                        data = await response.json()
                        print(f"[API] 响应数据: {str(data)[:200]}...")
                    except:
                        pass
            except:
                pass
        
        page.on("response", handle_response)
        
        note_url = "https://www.xiaohongshu.com/explore/687b72120000000017030614"
        
        print(f"\n打开笔记页面: {note_url}")
        print("请在浏览器中观察页面加载情况...")
        print("按回车键继续...")
        
        await page.goto(note_url, wait_until="domcontentloaded", timeout=60000)
        
        input("\n页面加载完成，请在浏览器中手动滚动查看评论，然后按回车继续...")
        
        # 等待用户操作
        await asyncio.sleep(2)
        
        print("\n关闭浏览器...")
        await browser.close()
        
        print(f"\n捕获到的评论API请求: {len(api_comments)}")


if __name__ == "__main__":
    asyncio.run(test_with_visible_browser())
