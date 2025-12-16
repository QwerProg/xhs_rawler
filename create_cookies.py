#!/usr/bin/env python3
"""
手动创建 Cookie 文件
从浏览器开发者工具复制 Cookie 值
"""
import json

# 从浏览器复制这些值（在小红书网站登录后，打开开发者工具 -> Application -> Cookies）
cookies = [
    {
        "name": "a1",
        "value": "在这里粘贴 a1 的值",
        "domain": ".xiaohongshu.com",
        "path": "/"
    },
    {
        "name": "web_session",
        "value": "在这里粘贴 web_session 的值",
        "domain": ".xiaohongshu.com",
        "path": "/"
    },
    {
        "name": "webId",
        "value": "在这里粘贴 webId 的值（如果有）",
        "domain": ".xiaohongshu.com",
        "path": "/"
    }
]

# 保存到文件
with open('cookies.json', 'w') as f:
    json.dump(cookies, f, ensure_ascii=False, indent=2)

print("Cookie 文件已创建: cookies.json")
print("请编辑此文件，填入实际的 Cookie 值")
