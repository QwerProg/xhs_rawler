"""
配置管理模块
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """应用配置"""
    
    # 应用配置
    APP_NAME: str = "XHS Crawler"
    DEBUG: bool = True
    
    # MySQL 配置
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = "LLlakuai12"
    MYSQL_DATABASE: str = "xhs_crawler"
    
    @property
    def DATABASE_URL(self) -> str:
        return f"mysql+asyncmy://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"
    
    # MinIO 配置
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_SECURE: bool = False
    MINIO_BUCKET_IMAGES: str = "xhs-images"
    MINIO_BUCKET_VIDEOS: str = "xhs-videos"
    
    # 爬虫配置
    CRAWL_DELAY_MIN: float = 3.0  # 最小请求间隔（秒）
    CRAWL_DELAY_MAX: float = 8.0  # 最大请求间隔（秒）
    CRAWL_TIMEOUT: int = 30000  # 页面超时（毫秒）
    CRAWL_MAX_RETRIES: int = 3  # 最大重试次数
    CRAWL_COMMENTS_LIMIT: int = 20  # 每个笔记爬取的评论数量
    
    # 消费者配置
    CONSUMER_POLL_INTERVAL: float = 2.0  # 任务轮询间隔（秒）
    CONSUMER_BATCH_SIZE: int = 1  # 每次获取的任务数量
    CONSUMER_WORKERS: int = 1  # 消费者并发数（建议保持1避免封号）
    
    # 小红书 Cookie 文件路径（需手动登录后保存）
    XHS_COOKIE_FILE: str = "cookies.json"
    
    # 小红书基础URL
    XHS_BASE_URL: str = "https://www.xiaohongshu.com"
    XHS_SEARCH_URL: str = "https://www.xiaohongshu.com/search_result"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
