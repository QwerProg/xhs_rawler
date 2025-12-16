"""
媒体文件模型
"""
from sqlalchemy import Column, BigInteger, String, Integer, Text, Enum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Media(Base):
    """媒体文件表"""
    __tablename__ = "media"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    note_id = Column(BigInteger, ForeignKey("notes.id", ondelete="CASCADE"), nullable=False)
    media_type = Column(
        Enum("image", "video", name="media_type"),
        nullable=False
    )
    media_index = Column(Integer, default=0, comment="媒体在笔记中的顺序")
    original_url = Column(Text, nullable=True)
    minio_bucket = Column(String(255), nullable=True)
    minio_object_key = Column(String(500), nullable=True)
    minio_url = Column(Text, nullable=True)
    file_size = Column(BigInteger, default=0)
    upload_status = Column(
        Enum("pending", "uploaded", "failed", name="upload_status"),
        default="pending"
    )
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    
    # 关联关系
    note = relationship("Note", back_populates="media")
    
    def __repr__(self):
        return f"<Media(id={self.id}, note_id={self.note_id}, type='{self.media_type}')>"
