"""
任务相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class KeywordInput(BaseModel):
    """单个关键词输入"""
    keyword: str = Field(..., min_length=1, max_length=255, description="搜索关键词")
    limit: int = Field(default=20, ge=1, le=100, description="爬取笔记数量")


class CrawlTaskRequest(BaseModel):
    """创建爬取任务请求"""
    keywords: List[KeywordInput] = Field(..., min_length=1, max_length=100, description="关键词列表")
    
    class Config:
        json_schema_extra = {
            "example": {
                "keywords": [
                    {"keyword": "美食推荐", "limit": 20},
                    {"keyword": "旅行攻略", "limit": 30}
                ]
            }
        }


class CrawlTaskResponse(BaseModel):
    """创建爬取任务响应"""
    success: bool = True
    message: str = "任务创建成功"
    keywords_count: int = Field(..., description="关键词数量")
    tasks_created: int = Field(..., description="创建的任务数量")
    keyword_ids: List[int] = Field(..., description="关键词ID列表")


class TaskStatusResponse(BaseModel):
    """任务状态响应"""
    keyword_id: int
    keyword: str
    status: str
    notes_limit: int
    notes_crawled: int
    created_at: datetime
    updated_at: Optional[datetime] = None
