"""
爬取任务模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, Enum, TIMESTAMP, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class CrawlTask(Base):
    """爬取任务表（生产者-消费者队列）"""
    __tablename__ = "crawl_tasks"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    task_type = Column(
        Enum("search", "note_detail", "comments", "media", name="task_type"),
        nullable=False
    )
    keyword_id = Column(BigInteger, ForeignKey("keywords.id", ondelete="CASCADE"), nullable=True)
    note_id = Column(BigInteger, nullable=True)  # 不设外键，避免循环依赖
    target_url = Column(Text, nullable=True)
    extra_data = Column(JSON, nullable=True, comment="任务附加数据")
    priority = Column(Integer, default=0, comment="优先级，越高越优先")
    status = Column(
        Enum("pending", "processing", "completed", "failed", name="task_status"),
        default="pending"
    )
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    error_message = Column(Text, nullable=True)
    started_at = Column(TIMESTAMP, nullable=True)
    completed_at = Column(TIMESTAMP, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    updated_at = Column(
        TIMESTAMP,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )
    
    # 关联关系
    keyword = relationship("Keyword", back_populates="tasks")
    
    def __repr__(self):
        return f"<CrawlTask(id={self.id}, type='{self.task_type}', status='{self.status}')>"
