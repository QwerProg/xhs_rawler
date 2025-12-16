"""
工具函数
"""
import re
from datetime import datetime, timedelta
from typing import Optional


def parse_count(text: str) -> int:
    """
    解析数量文本（如 1.2万、3.5亿）
    
    Args:
        text: 数量文本
        
    Returns:
        整数数量
    """
    if not text:
        return 0
    
    text = text.strip()
    
    try:
        if "万" in text:
            return int(float(text.replace("万", "")) * 10000)
        elif "亿" in text:
            return int(float(text.replace("亿", "")) * 100000000)
        else:
            # 移除逗号分隔符
            return int(text.replace(",", "").replace(" ", ""))
    except (ValueError, AttributeError):
        return 0


def parse_relative_time(text: str) -> Optional[datetime]:
    """
    解析相对时间文本
    
    Args:
        text: 时间文本（如 "刚刚", "5分钟前", "昨天"）
        
    Returns:
        datetime 对象
    """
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
            match = re.search(r"(\d+)", text)
            if match:
                minutes = int(match.group(1))
                return now - timedelta(minutes=minutes)
        
        # "X小时前"
        if "小时前" in text:
            match = re.search(r"(\d+)", text)
            if match:
                hours = int(match.group(1))
                return now - timedelta(hours=hours)
        
        # "X天前"
        if "天前" in text:
            match = re.search(r"(\d+)", text)
            if match:
                days = int(match.group(1))
                return now - timedelta(days=days)
        
        # "昨天"
        if "昨天" in text:
            return now - timedelta(days=1)
        
        # "前天"
        if "前天" in text:
            return now - timedelta(days=2)
        
        # "X周前"
        if "周前" in text:
            match = re.search(r"(\d+)", text)
            if match:
                weeks = int(match.group(1))
                return now - timedelta(weeks=weeks)
        
        # "X月前"
        if "月前" in text or "个月前" in text:
            match = re.search(r"(\d+)", text)
            if match:
                months = int(match.group(1))
                return now - timedelta(days=months * 30)
        
        # "MM-DD" 格式
        if re.match(r"^\d{1,2}-\d{1,2}$", text):
            return datetime.strptime(f"{now.year}-{text}", "%Y-%m-%d")
        
        # "YYYY-MM-DD" 格式
        if re.match(r"^\d{4}-\d{1,2}-\d{1,2}$", text):
            return datetime.strptime(text, "%Y-%m-%d")
        
        # "YYYY年MM月DD日" 格式
        if re.match(r"^\d{4}年\d{1,2}月\d{1,2}日$", text):
            return datetime.strptime(text, "%Y年%m月%d日")
        
        # "MM月DD日" 格式
        if re.match(r"^\d{1,2}月\d{1,2}日$", text):
            return datetime.strptime(f"{now.year}年{text}", "%Y年%m月%d日")
        
    except Exception:
        pass
    
    return None


def extract_note_id(url: str) -> Optional[str]:
    """
    从小红书URL提取笔记ID
    
    Args:
        url: 笔记URL
        
    Returns:
        笔记ID
    """
    if not url:
        return None
    
    # 尝试匹配 /explore/{id}
    match = re.search(r"/explore/([a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
    
    # 尝试匹配 /discovery/item/{id}
    match = re.search(r"/discovery/item/([a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
    
    # 尝试匹配 note_id 参数
    match = re.search(r"note_id=([a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
    
    return None


def extract_user_id(url: str) -> Optional[str]:
    """
    从小红书URL提取用户ID
    
    Args:
        url: 用户URL
        
    Returns:
        用户ID
    """
    if not url:
        return None
    
    match = re.search(r"/user/profile/([a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
    
    return None


def clean_text(text: str) -> str:
    """
    清理文本
    
    Args:
        text: 原始文本
        
    Returns:
        清理后的文本
    """
    if not text:
        return ""
    
    # 移除多余空白
    text = re.sub(r"\s+", " ", text)
    
    # 移除首尾空白
    text = text.strip()
    
    return text


def is_valid_image_url(url: str) -> bool:
    """
    检查是否为有效的图片URL
    
    Args:
        url: URL
        
    Returns:
        是否有效
    """
    if not url:
        return False
    
    # 排除头像等小图
    exclude_patterns = [
        "avatar",
        "profile",
        "icon",
        "logo",
        "emoji",
    ]
    
    url_lower = url.lower()
    for pattern in exclude_patterns:
        if pattern in url_lower:
            return False
    
    return True
