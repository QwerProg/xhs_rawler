"""
笔记模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, Enum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Note(Base):
    """笔记表"""
    __tablename__ = "notes"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    xhs_note_id = Column(String(64), nullable=False, unique=True, comment="小红书笔记ID")
    keyword_id = Column(BigInteger, ForeignKey("keywords.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(500), nullable=True)
    content = Column(Text, nullable=True)
    author_name = Column(String(255), nullable=True)
    author_id = Column(String(64), nullable=True)
    author_avatar = Column(Text, nullable=True)
    likes_count = Column(Integer, default=0)
    collects_count = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    share_count = Column(Integer, default=0)
    publish_time = Column(TIMESTAMP, nullable=True)
    note_type = Column(
        Enum("image", "video", name="note_type"),
        default="image"
    )
    note_url = Column(Text, nullable=True)
    cover_url = Column(Text, nullable=True)
    crawl_status = Column(
        Enum("pending", "detail_done", "comments_done", "completed", name="crawl_status"),
        default="pending"
    )
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    updated_at = Column(
        TIMESTAMP,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )
    
    # 关联关系
    keyword = relationship("Keyword", back_populates="notes")
    comments = relationship("Comment", back_populates="note", cascade="all, delete-orphan")
    media = relationship("Media", back_populates="note", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Note(id={self.id}, xhs_id='{self.xhs_note_id}', title='{self.title[:20] if self.title else ''}...')>"
