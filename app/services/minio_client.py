"""
MinIO 对象存储服务
"""
import io
import logging
from typing import Optional
from minio import Minio
from minio.error import S3Error

from app.config import settings

logger = logging.getLogger(__name__)


class MinIOService:
    """MinIO 存储服务"""
    
    def __init__(self):
        self.client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE
        )
        self._ensure_buckets()
    
    def _ensure_buckets(self):
        """确保存储桶存在"""
        buckets = [settings.MINIO_BUCKET_IMAGES, settings.MINIO_BUCKET_VIDEOS]
        for bucket in buckets:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"Created bucket: {bucket}")
            except S3Error as e:
                logger.error(f"Error creating bucket {bucket}: {e}")
    
    def upload_image(
        self,
        data: bytes,
        note_id: str,
        index: int,
        content_type: str = "image/jpeg"
    ) -> tuple[str, str, str]:
        """
        上传图片到 MinIO
        
        Args:
            data: 图片二进制数据
            note_id: 笔记ID
            index: 图片索引
            content_type: 内容类型
            
        Returns:
            (bucket, object_key, url)
        """
        bucket = settings.MINIO_BUCKET_IMAGES
        # 根据content_type确定扩展名
        ext = "jpg"
        if "png" in content_type:
            ext = "png"
        elif "webp" in content_type:
            ext = "webp"
        elif "gif" in content_type:
            ext = "gif"
        
        object_key = f"notes/{note_id}/{index}.{ext}"
        
        try:
            self.client.put_object(
                bucket,
                object_key,
                io.BytesIO(data),
                length=len(data),
                content_type=content_type
            )
            url = self.get_object_url(bucket, object_key)
            logger.info(f"Uploaded image: {object_key}")
            return bucket, object_key, url
        except S3Error as e:
            logger.error(f"Error uploading image: {e}")
            raise
    
    def upload_video(
        self,
        data: bytes,
        note_id: str,
        content_type: str = "video/mp4"
    ) -> tuple[str, str, str]:
        """
        上传视频到 MinIO
        
        Args:
            data: 视频二进制数据
            note_id: 笔记ID
            content_type: 内容类型
            
        Returns:
            (bucket, object_key, url)
        """
        bucket = settings.MINIO_BUCKET_VIDEOS
        ext = "mp4"
        if "webm" in content_type:
            ext = "webm"
        
        object_key = f"notes/{note_id}/video.{ext}"
        
        try:
            self.client.put_object(
                bucket,
                object_key,
                io.BytesIO(data),
                length=len(data),
                content_type=content_type
            )
            url = self.get_object_url(bucket, object_key)
            logger.info(f"Uploaded video: {object_key}")
            return bucket, object_key, url
        except S3Error as e:
            logger.error(f"Error uploading video: {e}")
            raise
    
    def get_object_url(self, bucket: str, object_key: str) -> str:
        """获取对象的访问URL"""
        protocol = "https" if settings.MINIO_SECURE else "http"
        return f"{protocol}://{settings.MINIO_ENDPOINT}/{bucket}/{object_key}"
    
    def delete_object(self, bucket: str, object_key: str) -> bool:
        """删除对象"""
        try:
            self.client.remove_object(bucket, object_key)
            return True
        except S3Error as e:
            logger.error(f"Error deleting object: {e}")
            return False


# 全局单例
minio_service: Optional[MinIOService] = None


def get_minio_service() -> MinIOService:
    """获取 MinIO 服务单例"""
    global minio_service
    if minio_service is None:
        minio_service = MinIOService()
    return minio_service
