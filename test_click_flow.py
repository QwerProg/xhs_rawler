#!/usr/bin/env python3
"""
测试通过首页搜索并点击笔记来加载评论
"""
import asyncio
import sys
sys.path.insert(0, '/Users/Chapman/xhs_rawler')

from playwright.async_api import async_playwright
from playwright_stealth import Stealth
import json


async def test_click_navigation():
    """测试点击导航"""
    
    print("启动 stealth 浏览器...")
    
    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(
        headless=True,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--disable-dev-shm-usage",
            "--no-sandbox",
        ]
    )
    
    context = await browser.new_context(
        viewport={"width": 1920, "height": 1080},
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        locale="zh-CN",
    )
    
    # 加载 cookies
    try:
        with open('/Users/Chapman/xhs_rawler/cookies.json', 'r') as f:
            cookies = json.load(f)
        await context.add_cookies(cookies)
        print(f"加载了 {len(cookies)} 个 cookies")
    except Exception as e:
        print(f"加载 cookies 失败: {e}")
    
    page = await context.new_page()
    
    # 应用 stealth
    stealth = Stealth(
        navigator_languages_override=("zh-CN", "zh"),
        navigator_platform_override="MacIntel",
    )
    await stealth.apply_stealth_async(page)
    
    # 监听评论 API
    comments_captured = []
    
    async def handle_response(response):
        try:
            if "api/sns/web/v2/comment" in response.url:
                print(f"\n[API] 捕获到评论请求: {response.url[:80]}...")
                data = await response.json()
                if data.get("success") and data.get("data", {}).get("comments"):
                    comments_captured.extend(data["data"]["comments"])
                    print(f"[API] 获取到 {len(data['data']['comments'])} 条评论")
        except:
            pass
    
    page.on("response", handle_response)
    
    try:
        # 1. 首先访问首页
        print("\n1. 访问小红书首页...")
        await page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(3)
        
        # 检查 navigator.webdriver
        webdriver = await page.evaluate("() => navigator.webdriver")
        print(f"   navigator.webdriver = {webdriver}")
        
        # 2. 搜索关键词
        print("\n2. 搜索 '美食'...")
        search_input = await page.query_selector('input[placeholder*="搜索"]')
        if search_input:
            await search_input.click()
            await search_input.fill("美食")
            await search_input.press("Enter")
            await asyncio.sleep(3)
        else:
            print("   未找到搜索框，尝试直接访问搜索页...")
            await page.goto("https://www.xiaohongshu.com/search_result?keyword=美食", wait_until="domcontentloaded")
            await asyncio.sleep(3)
        
        # 3. 点击第一个笔记
        print("\n3. 查找并点击第一个笔记...")
        note_cards = await page.query_selector_all('section.note-item, a[href*="/explore/"]')
        print(f"   找到 {len(note_cards)} 个笔记卡片")
        
        if note_cards:
            # 点击第一个
            await note_cards[0].click()
            print("   已点击笔记，等待详情加载...")
            await asyncio.sleep(5)
            
            # 尝试在弹窗中滚动
            print("\n4. 在笔记详情中滚动...")
            for i in range(3):
                await page.evaluate("window.scrollBy(0, 500)")
                await asyncio.sleep(1)
                print(f"   滚动 {i+1}/3")
        
        # 等待更多评论加载
        await asyncio.sleep(3)
        
        print(f"\n\n=== 总共捕获 {len(comments_captured)} 条评论 ===")
        
        if comments_captured:
            print("\n前 3 条评论内容:")
            for i, comment in enumerate(comments_captured[:3]):
                content = comment.get("content", "N/A")[:50]
                author = comment.get("user_info", {}).get("nickname", "N/A")
                print(f"  {i+1}. [{author}]: {content}...")
        
    except Exception as e:
        print(f"错误: {e}")
    
    await browser.close()
    await playwright.stop()
    print("\n测试完成!")


if __name__ == "__main__":
    asyncio.run(test_click_navigation())
