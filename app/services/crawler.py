"""
小红书 Playwright 爬虫服务
"""
import asyncio
import json
import logging
import random
import re
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from urllib.parse import quote, urljoin

import aiohttp
from playwright.async_api import async_playwright, Browser, Page, BrowserContext

from app.config import settings

logger = logging.getLogger(__name__)


class XHSCrawler:
    """小红书爬虫服务"""
    
    def __init__(self):
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._playwright = None
    
    async def init_browser(self):
        """初始化浏览器（带反检测）"""
        if self.browser is not None:
            return
        
        from playwright_stealth import Stealth
        
        self._playwright = await async_playwright().start()
        self.browser = await self._playwright.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--disable-infobars",
                "--disable-background-timer-throttling",
                "--disable-popup-blocking",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
                "--disable-window-activation",
                "--disable-focus-on-load",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-position=0,0",
            ]
        )
        
        # 创建上下文，设置 viewport 和 user agent
        self.context = await self.browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            geolocation={"longitude": 121.4737, "latitude": 31.2304},  # Shanghai
            permissions=["geolocation"],
        )
        
        # 加载 cookies
        await self._load_cookies()
        
        self.page = await self.context.new_page()
        
        # 应用 stealth 脚本（绕过自动化检测）
        stealth = Stealth(
            navigator_languages_override=("zh-CN", "zh"),
            navigator_platform_override="MacIntel",
        )
        await stealth.apply_stealth_async(self.page)
        
        # 设置超时
        self.page.set_default_timeout(settings.CRAWL_TIMEOUT)
        
        logger.info("浏览器以隐身模式初始化")
    
    async def _load_cookies(self):
        """加载保存的 cookies"""
        cookie_file = settings.XHS_COOKIE_FILE
        if os.path.exists(cookie_file):
            try:
                with open(cookie_file, "r", encoding="utf-8") as f:
                    cookies = json.load(f)
                await self.context.add_cookies(cookies)
                logger.info(f"加载了 {len(cookies)} 个cookies")
            except Exception as e:
                logger.warning(f"Failed to load cookies: {e}")
    
    async def save_cookies(self):
        """保存当前 cookies"""
        if self.context:
            cookies = await self.context.cookies()
            with open(settings.XHS_COOKIE_FILE, "w", encoding="utf-8") as f:
                json.dump(cookies, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved {len(cookies)} cookies")
    
    async def close(self):
        """关闭浏览器"""
        if self.page:
            await self.page.close()
            self.page = None
        if self.context:
            await self.context.close()
            self.context = None
        if self.browser:
            await self.browser.close()
            self.browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        logger.info("Browser closed")
    
    async def _random_delay(self):
        """随机延迟"""
        delay = random.uniform(settings.CRAWL_DELAY_MIN, settings.CRAWL_DELAY_MAX)
        await asyncio.sleep(delay)
    
    async def _scroll_page(self, times: int = 3):
        """滚动页面加载更多内容"""
        for _ in range(times):
            await self.page.evaluate("window.scrollBy(0, window.innerHeight)")
            await asyncio.sleep(1)
    
    def _parse_count(self, text: str) -> int:
        """解析数量文本（如 1.2万）"""
        if not text:
            return 0
        text = text.strip()
        try:
            if "万" in text:
                return int(float(text.replace("万", "")) * 10000)
            elif "亿" in text:
                return int(float(text.replace("亿", "")) * 100000000)
            else:
                return int(text.replace(",", ""))
        except (ValueError, AttributeError):
            return 0
    
    def _parse_publish_time(self, text: str) -> Optional[datetime]:
        """解析发布时间"""
        if not text:
            return None
        
        text = text.strip()
        now = datetime.now()
        
        try:
            # "刚刚"
            if "刚刚" in text:
                return now
            
            # "X分钟前"
            if "分钟前" in text:
                minutes = int(re.search(r"(\d+)", text).group(1))
                return now - timedelta(minutes=minutes)
            
            # "X小时前"
            if "小时前" in text:
                hours = int(re.search(r"(\d+)", text).group(1))
                return now - timedelta(hours=hours)
            
            # "X天前"
            if "天前" in text:
                days = int(re.search(r"(\d+)", text).group(1))
                return now - timedelta(days=days)
            
            # "昨天"
            if "昨天" in text:
                return now - timedelta(days=1)
            
            # "前天"
            if "前天" in text:
                return now - timedelta(days=2)
            
            # "MM-DD" 或 "YYYY-MM-DD"
            if re.match(r"\d{1,2}-\d{1,2}", text):
                if len(text.split("-")[0]) == 4:
                    return datetime.strptime(text, "%Y-%m-%d")
                else:
                    return datetime.strptime(f"{now.year}-{text}", "%Y-%m-%d")
            
            # 标准日期格式
            if re.match(r"\d{4}年\d{1,2}月\d{1,2}日", text):
                return datetime.strptime(text, "%Y年%m月%d日")
            
        except Exception as e:
            logger.warning(f"Failed to parse time: {text}, error: {e}")
        
        return None
    
    async def search_notes(
        self,
        keyword: str,
        limit: int = 20,
        sort_by: str = "general"  # general, time_descending, popularity_descending
    ) -> List[Dict[str, Any]]:
        """
        搜索笔记
        
        Args:
            keyword: 搜索关键词
            limit: 获取数量
            sort_by: 排序方式
            
        Returns:
            笔记列表
        """
        await self.init_browser()
        
        search_url = f"{settings.XHS_SEARCH_URL}?keyword={quote(keyword)}&source=web_search_result_notes"
        
        logger.info(f"Searching notes for keyword: {keyword}")
        
        notes = []
        
        try:
            await self.page.goto(search_url, wait_until="networkidle")
            await self._random_delay()
            
            # 点击筛选条件（如果需要按最热排序）
            # 小红书搜索默认综合排序，可以选择 "最热" 或 "最新"
            try:
                # 尝试点击"最热"筛选
                filter_btn = await self.page.query_selector('div[class*="filter"] span:has-text("最热")')
                if filter_btn:
                    await filter_btn.click()
                    await self._random_delay()
            except Exception as e:
                logger.debug(f"Filter not found or failed: {e}")
            
            # 筛选图文笔记
            try:
                type_filter = await self.page.query_selector('div[class*="filter"] span:has-text("图文")')
                if type_filter:
                    await type_filter.click()
                    await self._random_delay()
            except Exception as e:
                logger.debug(f"Type filter not found: {e}")
            
            # 滚动加载更多
            scroll_times = max(1, limit // 10)
            
            for _ in range(scroll_times):
                await self._scroll_page(1)
                await self._random_delay()
                
                # 获取笔记卡片
                cards = await self.page.query_selector_all('section.note-item, div[class*="note-item"], a[class*="cover"]')
                
                if len(notes) >= limit:
                    break
            
            # 重新获取所有笔记卡片
            cards = await self.page.query_selector_all('section.note-item')
            
            if not cards:
                # 尝试其他选择器
                cards = await self.page.query_selector_all('div[class*="note-item"]')
            
            if not cards:
                # 尝试通过链接获取
                cards = await self.page.query_selector_all('a[href*="/explore/"]')
            
            logger.info(f"Found {len(cards)} note cards")
            
            for card in cards[:limit]:
                try:
                    note_data = await self._parse_note_card(card)
                    if note_data and note_data.get("xhs_note_id"):
                        # 检查是否在半年内
                        if self._is_within_six_months(note_data.get("publish_time")):
                            notes.append(note_data)
                            logger.debug(f"Added note: {note_data.get('xhs_note_id')}")
                except Exception as e:
                    logger.warning(f"Failed to parse note card: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Search error: {e}")
            raise
        
        logger.info(f"Found {len(notes)} notes for keyword: {keyword}")
        return notes[:limit]
    
    async def _parse_note_card(self, card) -> Optional[Dict[str, Any]]:
        """解析笔记卡片"""
        try:
            # 获取笔记链接
            href = await card.get_attribute("href")
            if not href:
                link_elem = await card.query_selector("a[href*='/explore/']")
                if link_elem:
                    href = await link_elem.get_attribute("href")
            
            if not href:
                return None
            
            # 提取笔记ID
            note_id_match = re.search(r"/explore/([a-zA-Z0-9]+)", href)
            if not note_id_match:
                note_id_match = re.search(r"/discovery/item/([a-zA-Z0-9]+)", href)
            
            if not note_id_match:
                return None
            
            xhs_note_id = note_id_match.group(1)
            
            # 获取标题
            title = ""
            title_elem = await card.query_selector('span[class*="title"], div[class*="title"]')
            if title_elem:
                title = await title_elem.inner_text()
            
            # 获取作者
            author_name = ""
            author_elem = await card.query_selector('span[class*="author"], span[class*="name"]')
            if author_elem:
                author_name = await author_elem.inner_text()
            
            # 获取互动数据
            likes_count = 0
            likes_elem = await card.query_selector('span[class*="like"] span, span[class*="count"]')
            if likes_elem:
                likes_text = await likes_elem.inner_text()
                likes_count = self._parse_count(likes_text)
            
            # 获取封面图
            cover_url = ""
            img_elem = await card.query_selector("img")
            if img_elem:
                cover_url = await img_elem.get_attribute("src") or await img_elem.get_attribute("data-src") or ""
            
            return {
                "xhs_note_id": xhs_note_id,
                "title": title.strip() if title else "",
                "author_name": author_name.strip() if author_name else "",
                "likes_count": likes_count,
                "cover_url": cover_url,
                "note_url": urljoin(settings.XHS_BASE_URL, href),
                "note_type": "image",
            }
            
        except Exception as e:
            logger.warning(f"Parse note card error: {e}")
            return None
    
    async def search_notes_with_comments(
        self,
        keyword: str,
        limit: int = 20,
        comments_per_note: int = 10
    ) -> List[Dict[str, Any]]:
        """
        搜索笔记并同时获取评论
        
        通过点击每个笔记卡片来触发评论API，这是获取评论的唯一方法。
        
        Args:
            keyword: 搜索关键词
            limit: 获取笔记数量
            comments_per_note: 每个笔记获取的评论数量
            
        Returns:
            包含评论的笔记列表
        """
        await self.init_browser()
        
        search_url = f"{settings.XHS_SEARCH_URL}?keyword={quote(keyword)}&source=web_search_result_notes"
        
        logger.info(f"搜索带有评论的笔记: {keyword}")
        
        results = []
        captured_comments = {}  # note_id -> comments list
        captured_details = {}   # note_id -> note detail
        
        # 设置响应拦截器
        async def handle_response(response):
            try:
                url = response.url
                
                # 捕获评论API响应
                if "api/sns/web/v2/comment" in url:
                    # 提取URL中的note_id
                    import urllib.parse
                    parsed = urllib.parse.urlparse(url)
                    params = urllib.parse.parse_qs(parsed.query)
                    note_id = params.get("note_id", [""])[0]
                    
                    if note_id:
                        data = await response.json()
                        if data.get("success") and data.get("data", {}).get("comments"):
                            if note_id not in captured_comments:
                                captured_comments[note_id] = []
                            for comment in data["data"]["comments"]:
                                captured_comments[note_id].append({
                                    "xhs_comment_id": comment.get("id", ""),
                                    "content": comment.get("content", ""),
                                    "author_name": comment.get("user_info", {}).get("nickname", ""),
                                    "author_id": comment.get("user_info", {}).get("user_id", ""),
                                    "author_avatar": comment.get("user_info", {}).get("image", ""),
                                    "likes_count": comment.get("like_count", 0),
                                    "reply_count": len(comment.get("sub_comments", [])),
                                })
                            logger.info(f"Captured {len(captured_comments[note_id])} comments for note: {note_id}")
                
                # 捕获笔记详情API响应
                if "api/sns/web/v1/feed" in url or "api/sns/web/v2/note" in url:
                    data = await response.json()
                    if data.get("success"):
                        items = data.get("data", {}).get("items", [])
                        for item in items:
                            note_card = item.get("note_card", {})
                            note_id = note_card.get("note_id") or item.get("id")
                            if note_id:
                                captured_details[note_id] = note_card
                                
            except Exception as e:
                logger.debug(f"Response parse error: {e}")
        
        self.page.on("response", handle_response)
        
        try:
            # 1. 访问搜索页面
            await self.page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(3)
            
            # 2. 滚动加载更多笔记
            scroll_times = max(2, limit // 10)
            for _ in range(scroll_times):
                await self._scroll_page(1)
                await asyncio.sleep(1)
            
            # 3. 获取所有笔记卡片
            cards = await self.page.query_selector_all('section.note-item, a[href*="/explore/"]')
            logger.info(f"Found {len(cards)} note cards")
            
            # 4. 依次点击每个笔记卡片
            processed = 0
            for i, card in enumerate(cards):
                if processed >= limit:
                    break
                
                try:
                    # 获取笔记链接
                    href = await card.get_attribute("href")
                    if not href:
                        link = await card.query_selector('a[href*="/explore/"]')
                        if link:
                            href = await link.get_attribute("href")
                    
                    if not href:
                        continue
                    
                    # 提取笔记ID
                    note_id_match = re.search(r"/explore/([a-zA-Z0-9]+)", href)
                    if not note_id_match:
                        continue
                    
                    note_id = note_id_match.group(1)
                    
                    # 解析卡片基本信息
                    note_data = await self._parse_note_card(card)
                    if not note_data:
                        continue
                    
                    # 点击卡片打开详情弹窗（触发评论API）
                    logger.info(f"Clicking note {processed+1}/{limit}: {note_id}")
                    
                    # 使用click_and_wait来确保弹窗打开
                    await card.click()
                    await asyncio.sleep(2)  # 等待API响应
                    
                    # 在弹窗中滚动以加载更多评论
                    for _ in range(2):
                        await self.page.evaluate("window.scrollBy(0, 300)")
                        await asyncio.sleep(0.5)
                    
                    # 关闭弹窗（按ESC键）
                    await self.page.keyboard.press("Escape")
                    await asyncio.sleep(1)
                    
                    # 保存结果
                    note_data["comments"] = captured_comments.get(note_id, [])[:comments_per_note]
                    
                    # 从捕获的详情中提取所有图片
                    images = []
                    if note_id in captured_details:
                        detail = captured_details[note_id]
                        # 尝试从 image_list 提取图片
                        image_list = detail.get("image_list", [])
                        for idx, img in enumerate(image_list):
                            # 尝试获取高清图 URL
                            img_url = img.get("url_default") or img.get("url") or img.get("info_list", [{}])[0].get("url", "")
                            if img_url:
                                images.append({
                                    "index": idx,
                                    "url": img_url,
                                    "type": "image"
                                })
                        logger.info(f"Extracted {len(images)} images from note detail API")
                    
                    # 如果 API 没有返回图片，至少保留 cover_url
                    if not images and note_data.get("cover_url"):
                        images.append({
                            "index": 0,
                            "url": note_data["cover_url"],
                            "type": "image"
                        })
                    
                    note_data["images"] = images
                    results.append(note_data)
                    processed += 1
                    
                    logger.info(f"Processed note {note_id}: {len(note_data['comments'])} comments, {len(images)} images")
                    
                except Exception as e:
                    logger.warning(f"Failed to process note card {i}: {e}")
                    # 确保弹窗关闭
                    try:
                        await self.page.keyboard.press("Escape")
                        await asyncio.sleep(0.5)
                    except:
                        pass
                    continue
            
        except Exception as e:
            logger.error(f"Search with comments error: {e}")
            raise
        finally:
            self.page.remove_listener("response", handle_response)
        
        logger.info(f"Completed: {len(results)} notes with comments")
        return results
    
    def _is_within_six_months(self, publish_time: Optional[datetime]) -> bool:
        """检查是否在半年内"""
        if not publish_time:
            return True  # 如果没有发布时间，默认包含
        
        six_months_ago = datetime.now() - timedelta(days=180)
        return publish_time >= six_months_ago
    
    async def get_note_detail(self, note_url: str) -> Optional[Dict[str, Any]]:
        """
        获取笔记详情
        
        Args:
            note_url: 笔记URL
            
        Returns:
            笔记详情
        """
        await self.init_browser()
        
        logger.info(f"获取笔记详情: {note_url}")
        
        try:
            await self.page.goto(note_url, wait_until="networkidle")
            await self._random_delay()
            
            # 提取笔记ID
            note_id_match = re.search(r"/explore/([a-zA-Z0-9]+)", note_url)
            if not note_id_match:
                note_id_match = re.search(r"/discovery/item/([a-zA-Z0-9]+)", note_url)
            
            xhs_note_id = note_id_match.group(1) if note_id_match else ""
            
            # 获取标题
            title = ""
            title_elem = await self.page.query_selector('div[id="detail-title"], h1[class*="title"], div[class*="title"]')
            if title_elem:
                title = await title_elem.inner_text()
            
            # 获取内容
            content = ""
            content_elem = await self.page.query_selector('div[id="detail-desc"], div[class*="desc"], span[class*="desc"]')
            if content_elem:
                content = await content_elem.inner_text()
            
            # 获取作者信息
            author_name = ""
            author_id = ""
            author_avatar = ""
            
            author_elem = await self.page.query_selector('a[class*="author"], div[class*="author-wrapper"]')
            if author_elem:
                name_elem = await author_elem.query_selector('span[class*="name"], span[class*="username"]')
                if name_elem:
                    author_name = await name_elem.inner_text()
                
                href = await author_elem.get_attribute("href")
                if href:
                    match = re.search(r"/user/profile/([a-zA-Z0-9]+)", href)
                    if match:
                        author_id = match.group(1)
                
                avatar_elem = await author_elem.query_selector("img")
                if avatar_elem:
                    author_avatar = await avatar_elem.get_attribute("src") or ""
            
            # 获取互动数据
            likes_count = 0
            collects_count = 0
            comments_count = 0
            share_count = 0
            
            # 尝试获取点赞数
            interact_elems = await self.page.query_selector_all('span[class*="count"], span[class*="like-wrapper"] span, div[class*="engage-bar"] span')
            
            for elem in interact_elems:
                text = await elem.inner_text()
                parent = await elem.evaluate_handle("el => el.parentElement")
                parent_html = await parent.evaluate("el => el.outerHTML")
                
                if "like" in parent_html.lower() or "点赞" in parent_html:
                    likes_count = self._parse_count(text)
                elif "collect" in parent_html.lower() or "收藏" in parent_html:
                    collects_count = self._parse_count(text)
                elif "comment" in parent_html.lower() or "评论" in parent_html:
                    comments_count = self._parse_count(text)
                elif "share" in parent_html.lower() or "分享" in parent_html:
                    share_count = self._parse_count(text)
            
            # 获取发布时间
            publish_time = None
            time_elem = await self.page.query_selector('span[class*="date"], span[class*="time"], div[class*="date"]')
            if time_elem:
                time_text = await time_elem.inner_text()
                publish_time = self._parse_publish_time(time_text)
            
            # 获取图片列表
            images = []
            img_elems = await self.page.query_selector_all('div[class*="swiper"] img, div[class*="carousel"] img, div[class*="slide"] img')
            
            if not img_elems:
                # 尝试其他选择器
                img_elems = await self.page.query_selector_all('img[class*="note-image"], img[class*="media"]')
            
            for i, img_elem in enumerate(img_elems):
                src = await img_elem.get_attribute("src")
                if not src:
                    src = await img_elem.get_attribute("data-src")
                if src and "avatar" not in src and "profile" not in src:
                    # 获取高清图
                    if "?" in src:
                        src = src.split("?")[0]
                    images.append({
                        "index": i,
                        "url": src,
                        "type": "image"
                    })
            
            # 检查是否为视频笔记
            note_type = "image"
            video_elem = await self.page.query_selector('video source, video[src]')
            video_url = None
            
            if video_elem:
                note_type = "video"
                video_url = await video_elem.get_attribute("src")
                if not video_url:
                    source = await self.page.query_selector("video source")
                    if source:
                        video_url = await source.get_attribute("src")
            
            result = {
                "xhs_note_id": xhs_note_id,
                "title": title.strip() if title else "",
                "content": content.strip() if content else "",
                "author_name": author_name.strip() if author_name else "",
                "author_id": author_id,
                "author_avatar": author_avatar,
                "likes_count": likes_count,
                "collects_count": collects_count,
                "comments_count": comments_count,
                "share_count": share_count,
                "publish_time": publish_time,
                "note_type": note_type,
                "note_url": note_url,
                "images": images,
                "video_url": video_url,
            }
            
            logger.info(f"Got note detail: {xhs_note_id}, title: {title[:30] if title else 'N/A'}...")
            return result
            
        except Exception as e:
            logger.error(f"Get note detail error: {e}")
            raise
    
    async def get_note_comments(
        self,
        note_url: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        获取笔记评论 - 通过点击笔记卡片触发评论API
        
        小红书只有在点击笔记卡片打开详情弹窗时才会加载评论API。
        直接访问URL不会触发评论加载。
        
        Args:
            note_url: 笔记URL
            limit: 获取评论数量
            
        Returns:
            评论列表
        """
        await self.init_browser()
        
        # 提取笔记ID
        note_id_match = re.search(r"/explore/([a-zA-Z0-9]+)", note_url)
        target_note_id = note_id_match.group(1) if note_id_match else ""
        
        logger.info(f"Getting comments for note: {target_note_id}, limit: {limit}")
        
        api_comments = []
        
        # 设置请求拦截器
        async def handle_response(response):
            nonlocal api_comments
            try:
                url = response.url
                if "api/sns/web/v2/comment" in url:
                    data = await response.json()
                    if data.get("success") and data.get("data", {}).get("comments"):
                        for comment in data["data"]["comments"]:
                            api_comments.append({
                                "xhs_comment_id": comment.get("id", ""),
                                "content": comment.get("content", ""),
                                "author_name": comment.get("user_info", {}).get("nickname", ""),
                                "author_id": comment.get("user_info", {}).get("user_id", ""),
                                "author_avatar": comment.get("user_info", {}).get("image", ""),
                                "likes_count": comment.get("like_count", 0),
                                "reply_count": len(comment.get("sub_comments", [])),
                                "comment_time": None,
                            })
                        logger.info(f"Captured {len(api_comments)} comments from API")
            except Exception as e:
                logger.debug(f"Response parse error: {e}")
        
        self.page.on("response", handle_response)
        
        try:
            # 策略: 从首页开始，搜索并点击笔记卡片
            
            # 1. 首先访问首页确保页面正常
            current_url = self.page.url
            if "xiaohongshu.com" not in current_url:
                await self.page.goto("https://www.xiaohongshu.com", wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(2)
            
            # 2. 尝试在当前页面查找目标笔记的链接并点击
            note_link_selector = f'a[href*="/explore/{target_note_id}"]'
            note_link = await self.page.query_selector(note_link_selector)
            
            if note_link:
                logger.info(f"Found note link, clicking...")
                await note_link.click()
                await asyncio.sleep(3)
            else:
                # 3. 如果找不到，直接导航到笔记URL（会显示详情但不触发评论API）
                # 然后尝试刷新或重新触发
                logger.info(f"Note link not found, navigating directly to {note_url}")
                await self.page.goto(note_url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(3)
                
                # 尝试点击页面上的任意笔记卡片来触发弹窗机制
                # 然后按ESC关闭，再点击当前页面的某个触发评论的元素
                try:
                    # 尝试触发页面上的评论区
                    await self.page.keyboard.press("End")  # 滚动到底部
                    await asyncio.sleep(1)
                except:
                    pass
            
            # 4. 等待评论API响应（最多15秒）
            for i in range(15):
                if api_comments:
                    logger.info(f"Comments loaded after {i+1} seconds")
                    break
                await asyncio.sleep(1)
            
            # 5. 滚动加载更多评论
            for _ in range(3):
                await self.page.evaluate("window.scrollBy(0, 600)")
                await asyncio.sleep(1)
                if len(api_comments) >= limit:
                    break
            
        except Exception as e:
            logger.error(f"Get comments error: {e}")
            raise
        finally:
            self.page.remove_listener("response", handle_response)
        
        result = api_comments[:limit]
        logger.info(f"Returning {len(result)} comments")
        return result
    
    async def _parse_comment(self, elem, index: int) -> Optional[Dict[str, Any]]:
        """解析评论元素"""
        try:
            # 获取评论ID（从元素属性或生成）
            comment_id = await elem.get_attribute("data-id") or await elem.get_attribute("id") or f"comment_{index}"
            
            # 获取评论内容
            content = ""
            content_elem = await elem.query_selector('span[class*="content"], div[class*="content"], span[class*="note-text"]')
            if content_elem:
                content = await content_elem.inner_text()
            
            # 获取作者
            author_name = ""
            author_id = ""
            author_avatar = ""
            
            author_elem = await elem.query_selector('a[class*="author"], span[class*="name"], a[class*="nickname"]')
            if author_elem:
                author_name = await author_elem.inner_text()
                href = await author_elem.get_attribute("href")
                if href:
                    match = re.search(r"/user/profile/([a-zA-Z0-9]+)", href)
                    if match:
                        author_id = match.group(1)
            
            avatar_elem = await elem.query_selector('img[class*="avatar"]')
            if avatar_elem:
                author_avatar = await avatar_elem.get_attribute("src") or ""
            
            # 获取点赞数
            likes_count = 0
            likes_elem = await elem.query_selector('span[class*="like"] span, span[class*="count"]')
            if likes_elem:
                likes_text = await likes_elem.inner_text()
                likes_count = self._parse_count(likes_text)
            
            # 获取回复数
            reply_count = 0
            reply_elem = await elem.query_selector('span[class*="reply"]')
            if reply_elem:
                reply_text = await reply_elem.inner_text()
                reply_count = self._parse_count(reply_text)
            
            # 获取评论时间
            comment_time = None
            time_elem = await elem.query_selector('span[class*="time"], span[class*="date"]')
            if time_elem:
                time_text = await time_elem.inner_text()
                comment_time = self._parse_publish_time(time_text)
            
            return {
                "xhs_comment_id": str(comment_id),
                "content": content.strip() if content else "",
                "author_name": author_name.strip() if author_name else "",
                "author_id": author_id,
                "author_avatar": author_avatar,
                "likes_count": likes_count,
                "reply_count": reply_count,
                "comment_time": comment_time,
            }
            
        except Exception as e:
            logger.warning(f"Parse comment error: {e}")
            return None
    
    async def download_media(self, url: str) -> Optional[bytes]:
        """
        下载媒体文件
        
        Args:
            url: 媒体URL
            
        Returns:
            二进制数据
        """
        if not url:
            return None
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Referer": settings.XHS_BASE_URL,
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=30) as response:
                    if response.status == 200:
                        data = await response.read()
                        logger.info(f"Downloaded media: {len(data)} bytes")
                        return data
                    else:
                        logger.warning(f"Download failed: HTTP {response.status}")
                        return None
        except Exception as e:
            logger.error(f"Download media error: {e}")
            return None


# 全局爬虫实例
_crawler: Optional[XHSCrawler] = None


async def get_crawler() -> XHSCrawler:
    """获取爬虫实例"""
    global _crawler
    if _crawler is None:
        _crawler = XHSCrawler()
    return _crawler


async def close_crawler():
    """关闭爬虫"""
    global _crawler
    if _crawler:
        await _crawler.close()
        _crawler = None
