"""
关键词相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class KeywordResponse(BaseModel):
    """关键词响应"""
    id: int
    keyword: str
    status: str
    notes_limit: int
    notes_crawled: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class KeywordListResponse(BaseModel):
    """关键词列表响应"""
    success: bool = True
    total: int = Field(..., description="总数量")
    keywords: List[KeywordResponse] = Field(..., description="关键词列表")
