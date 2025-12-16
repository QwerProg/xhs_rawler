"""
关键词模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, Enum, TIMESTAMP
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Keyword(Base):
    """关键词表"""
    __tablename__ = "keywords"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    keyword = Column(String(255), nullable=False, unique=True)
    notes_limit = Column(Integer, default=20, comment="每个关键词爬取的笔记数量")
    notes_crawled = Column(Integer, default=0, comment="已爬取的笔记数量")
    status = Column(
        Enum("pending", "processing", "completed", "failed", name="keyword_status"),
        default="pending"
    )
    error_message = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    updated_at = Column(
        TIMESTAMP,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )
    
    # 关联关系
    tasks = relationship("CrawlTask", back_populates="keyword", cascade="all, delete-orphan")
    notes = relationship("Note", back_populates="keyword")
    
    def __repr__(self):
        return f"<Keyword(id={self.id}, keyword='{self.keyword}', status='{self.status}')>"
