# 小红书爬虫

基于 **FastAPI + Playwright + MySQL + MinIO** ，采用异步生产者-消费者架构。

## ✨ 功能特点

| 功能 | 描述 |
|------|------|
| 🚀 异步架构 | 生产者-消费者模式，数据库轮询实现任务队列 |
| 📦 批量爬取 | 支持 50-100 个关键词并发处理 |
| 📝 完整数据 | 标题、内容、点赞、收藏、评论数、分享数 |
| 🖼️ 媒体存储 | 自动下载图片/视频到 MinIO 对象存储 |
| 💬 评论采集 | 支持爬取笔记评论及子评论 |
| 🔄 自动重试 | 失败任务自动重试，支持配置最大重试次数 |
| 📊 RESTful API | 标准接口，易于集成 |

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                       FastAPI Server                        │
├─────────────────────────────────────────────────────────────┤
│  API Layer (/api/crawl)                                     │
│  ├── POST /task        - 创建爬取任务                        │
│  ├── GET  /keywords    - 查询关键词列表                       │
│  ├── GET  /result      - 查询爬取结果                        │
│  └── GET  /task/status - 查询任务状态                        │
├─────────────────────────────────────────────────────────────┤
│  Services Layer                                             │
│  ├── TaskProducer  - 生产搜索/详情/评论任务                   │
│  ├── TaskConsumer  - 消费任务，调度爬虫执行                   │
│  ├── Crawler       - Playwright 浏览器爬虫                   │
│  └── MinioClient   - 媒体文件上传到 MinIO                    │
├─────────────────────────────────────────────────────────────┤
│  Data Layer                                                 │
│  ├── MySQL    - 关键词、笔记、评论、任务队列                   │
│  └── MinIO    - 图片、视频对象存储                            │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 1. 启动基础设施

```bash
# 启动 MySQL 和 MinIO
docker-compose up -d
```

### 2. 安装依赖

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # macOS/Linux
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium
```

### 3. 配置 Cookie（重要⚠️）

由于小红书的反爬机制，需要手动登录获取 Cookie：

```bash
# 方式一：使用脚本登录
python create_cookies.py

# 方式二：手动登录
python -c "
import asyncio
from playwright.async_api import async_playwright

async def login():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto('https://www.xiaohongshu.com')
        input('请在浏览器中登录小红书，完成后按回车...')
        cookies = await context.cookies()
        import json
        with open('cookies.json', 'w') as f:
            json.dump(cookies, f)
        print('Cookie 已保存到 cookies.json')
        await browser.close()

asyncio.run(login())
"
```

### 4. 启动服务

```bash
# 开发模式（自动重载）
uvicorn app.main:app --reload

# 生产模式
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

## 📚 API 接口

### 创建爬取任务

```bash
POST /api/crawl/task

# 请求体
{
    "keywords": [
        {"keyword": "美食推荐", "limit": 20},
        {"keyword": "旅行攻略", "limit": 30}
    ]
}

# 响应
{
    "success": true,
    "message": "成功创建 2 个爬取任务",
    "keywords_count": 2,
    "tasks_created": 2,
    "keyword_ids": [1, 2]
}
```

### 查询关键词列表

```bash
GET /api/crawl/keywords?status=completed&page=1&page_size=20

# 响应
{
    "success": true,
    "total": 10,
    "keywords": [
        {
            "id": 1,
            "keyword": "美食推荐",
            "status": "completed",
            "notes_limit": 20,
            "notes_crawled": 20,
            "created_at": "2024-01-01T12:00:00"
        }
    ]
}
```

### 查询爬取结果

```bash
GET /api/crawl/result?keyword=美食推荐&page=1&page_size=20&include_comments=true&include_media=true

# 响应
{
    "success": true,
    "keyword": "美食推荐",
    "keyword_status": "completed",
    "total_notes": 20,
    "notes": [
        {
            "id": 1,
            "xhs_note_id": "abc123",
            "title": "超好吃的美食推荐",
            "content": "...",
            "author_name": "美食博主",
            "likes_count": 1000,
            "collects_count": 500,
            "comments_count": 200,
            "share_count": 100,
            "note_type": "image",
            "crawl_status": "completed",
            "media": [
                {
                    "id": 1,
                    "media_type": "image",
                    "media_index": 0,
                    "original_url": "https://...",
                    "minio_url": "http://localhost:9000/xhs-images/..."
                }
            ],
            "comments": [
                {
                    "id": 1,
                    "content": "太好吃了！",
                    "author_name": "用户A",
                    "likes_count": 50,
                    "reply_count": 3
                }
            ]
        }
    ]
}
```

### 查询任务状态

```bash
GET /api/crawl/task/status?keyword_id=1

# 响应
{
    "success": true,
    "status_counts": {
        "pending": 5,
        "processing": 1,
        "completed": 10,
        "failed": 0
    },
    "total": 16
}
```

## 📁 项目结构

```
xhs_rawler/
├── app/
│   ├── main.py              # FastAPI 应用入口
│   ├── config.py            # 配置管理
│   ├── database.py          # 异步数据库连接
│   ├── models/              # SQLAlchemy ORM 模型
│   │   ├── keyword.py       # 关键词模型
│   │   ├── note.py          # 笔记模型
│   │   ├── comment.py       # 评论模型
│   │   ├── media.py         # 媒体模型
│   │   └── task.py          # 任务模型
│   ├── schemas/             # Pydantic 请求/响应模型
│   │   ├── crawl.py         # 爬取任务模型
│   │   ├── keyword.py       # 关键词模型
│   │   ├── note.py          # 笔记模型
│   │   └── result.py        # 结果模型
│   ├── api/                 # API 路由
│   │   └── crawl.py         # 爬取相关接口
│   ├── services/            # 业务逻辑层
│   │   ├── crawler.py       # Playwright 爬虫核心
│   │   ├── task_producer.py # 任务生产者
│   │   ├── task_consumer.py # 任务消费者
│   │   └── minio_client.py  # MinIO 客户端
│   └── utils/               # 工具函数
│       └── helpers.py       # 通用工具
├── cookies.json             # 小红书登录 Cookie
├── docker-compose.yml       # Docker 服务编排
├── init.sql                 # 数据库初始化脚本
├── requirements.txt         # Python 依赖
├── create_cookies.py        # Cookie 获取脚本
├── download_media.py        # 媒体下载工具
└── README.md
```

## ⚙️ 配置说明

可通过环境变量或 `.env` 文件配置：

```env
# MySQL 数据库
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=xhs_crawler

# MinIO 对象存储
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=xhs-media

# 爬虫配置
CRAWL_DELAY_MIN=3.0          # 最小请求间隔（秒）
CRAWL_DELAY_MAX=8.0          # 最大请求间隔（秒）
CRAWL_COMMENTS_LIMIT=20      # 每个笔记爬取评论数
HEADLESS=true                # 是否无头模式运行

# Cookie
COOKIES_FILE=cookies.json    # Cookie 文件路径
```

## 📊 数据库表结构

| 表名 | 说明 |
|------|------|
| `keywords` | 关键词表，存储搜索关键词及状态 |
| `notes` | 笔记表，存储笔记详情（标题、内容、互动数据等）|
| `comments` | 评论表，存储笔记评论及子评论 |
| `media` | 媒体表，存储图片/视频 URL 及 MinIO 地址 |
| `crawl_tasks` | 任务队列表，生产者-消费者模式的任务调度 |

## ⚠️ 注意事项

1. **反爬机制**：小红书有严格的反爬措施，请适当控制爬取频率
2. **Cookie 过期**：Cookie 会定期过期（通常 7-30 天），需要重新登录获取
3. **法律合规**：爬取数据仅供个人研究使用，请遵守相关法律法规
4. **单消费者**：建议保持单消费者运行，避免账号被封禁
5. **IP 限制**：高频请求可能触发 IP 限制，建议配合代理使用

## 🔗 服务地址

| 服务 | 地址 | 说明 |
|------|------|------|
| API 文档 | http://localhost:8000/docs | Swagger UI |
| ReDoc | http://localhost:8000/redoc | 备用文档 |
| MinIO 控制台 | http://localhost:9001 | 用户名/密码: minioadmin |

## 📝 开发脚本

```bash
# 测试评论爬取
python test_comments.py

# 测试完整流程
python test_full_flow.py

# 手动下载媒体
python download_media.py
```
