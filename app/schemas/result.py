"""
爬取结果相关的 Pydantic 模型
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class MediaResponse(BaseModel):
    """媒体文件响应"""
    id: int
    media_type: str
    media_index: int
    original_url: Optional[str] = None
    minio_url: Optional[str] = None
    file_size: int = 0
    upload_status: str
    
    class Config:
        from_attributes = True


class CommentResponse(BaseModel):
    """评论响应"""
    id: int
    xhs_comment_id: str
    content: Optional[str] = None
    author_name: Optional[str] = None
    author_id: Optional[str] = None
    likes_count: int = 0
    reply_count: int = 0
    comment_time: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class NoteResponse(BaseModel):
    """笔记响应"""
    id: int
    xhs_note_id: str
    title: Optional[str] = None
    content: Optional[str] = None
    author_name: Optional[str] = None
    author_id: Optional[str] = None
    likes_count: int = 0
    collects_count: int = 0
    comments_count: int = 0
    share_count: int = 0
    publish_time: Optional[datetime] = None
    note_type: str = "image"
    note_url: Optional[str] = None
    cover_url: Optional[str] = None
    crawl_status: str
    created_at: datetime
    
    # 关联数据
    media: List[MediaResponse] = Field(default_factory=list)
    comments: List[CommentResponse] = Field(default_factory=list)
    
    class Config:
        from_attributes = True


class CrawlResultResponse(BaseModel):
    """爬取结果响应"""
    success: bool = True
    keyword: str
    keyword_status: str
    total_notes: int = Field(..., description="笔记总数")
    notes: List[NoteResponse] = Field(..., description="笔记列表")
