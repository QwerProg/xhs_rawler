"""
小红书爬虫系统 - FastAPI 应用入口
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db, close_db
from app.api import crawl_router
from app.services.task_consumer import start_consumer, stop_consumer
from app.services.crawler import close_crawler

# 配置日志
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("Starting XHS Crawler API...")
    
    # 启动时初始化
    try:
        # 初始化数据库表（如果需要）
        # await init_db()
        
        # 启动任务消费者
        await start_consumer()
        logger.info("Task consumer started")
        
    except Exception as e:
        logger.error(f"Startup error: {e}")
        raise
    
    yield
    
    # 关闭时清理
    logger.info("Shutting down XHS Crawler API...")
    
    try:
        # 停止任务消费者
        await stop_consumer()
        
        # 关闭爬虫
        await close_crawler()
        
        # 关闭数据库连接
        await close_db()
        
        logger.info("Cleanup completed")
        
    except Exception as e:
        logger.error(f"Shutdown error: {e}")


# 创建 FastAPI 应用
app = FastAPI(
    title="小红书爬虫系统",
    description="""
## 功能概述

异步爬取小红书笔记数据的后台服务，支持：

- 批量关键词爬取
- 笔记详情提取（标题、内容、互动数据）
- 评论数据爬取（按热度排序）
- 图片/视频自动下载到 MinIO

## 架构说明

采用**生产者-消费者**异步架构：

1. **生产者**: 接收 API 请求，将任务写入数据库队列
2. **消费者**: 后台轮询数据库，异步执行爬取任务
3. **存储**: MySQL 存储结构化数据，MinIO 存储媒体文件

## 使用流程

1. 调用 `POST /api/crawl/task` 创建爬取任务
2. 通过 `GET /api/crawl/keywords` 查看任务状态
3. 任务完成后，调用 `GET /api/crawl/result` 获取结果
    """,
    version="1.0.0",
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(crawl_router)


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.APP_NAME,
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )
