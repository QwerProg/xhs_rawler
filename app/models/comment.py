"""
评论模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Comment(Base):
    """评论表"""
    __tablename__ = "comments"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    xhs_comment_id = Column(String(64), nullable=False)
    note_id = Column(BigInteger, ForeignKey("notes.id", ondelete="CASCADE"), nullable=False)
    parent_comment_id = Column(BigInteger, nullable=True, comment="父评论ID，用于回复")
    content = Column(Text, nullable=True)
    author_name = Column(String(255), nullable=True)
    author_id = Column(String(64), nullable=True)
    author_avatar = Column(Text, nullable=True)
    likes_count = Column(Integer, default=0)
    reply_count = Column(Integer, default=0)
    comment_time = Column(TIMESTAMP, nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    
    # 关联关系
    note = relationship("Note", back_populates="comments")
    
    def __repr__(self):
        return f"<Comment(id={self.id}, note_id={self.note_id}, content='{self.content[:20] if self.content else ''}...')>"
