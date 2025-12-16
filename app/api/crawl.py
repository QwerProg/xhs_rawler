"""
爬取相关的 API 路由
"""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Keyword, Note, Comment, Media
from app.schemas import (
    CrawlTaskRequest,
    CrawlTaskResponse,
    KeywordResponse,
    KeywordListResponse,
    NoteResponse,
    MediaResponse,
    CommentResponse,
    CrawlResultResponse,
)
from app.services.task_producer import TaskProducer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/crawl", tags=["crawl"])


@router.post("/task", response_model=CrawlTaskResponse)
async def create_crawl_task(
    request: CrawlTaskRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    创建爬取任务
    
    接收关键词列表，为每个关键词创建搜索任务，后台异步执行爬取。
    
    - **keywords**: 关键词列表，每个包含 keyword 和 limit
    
    返回创建的任务信息。
    """
    try:
        producer = TaskProducer(db)
        tasks_created, keyword_ids = await producer.create_search_tasks(request.keywords)
        
        return CrawlTaskResponse(
            success=True,
            message=f"成功创建 {tasks_created} 个爬取任务",
            keywords_count=len(request.keywords),
            tasks_created=tasks_created,
            keyword_ids=keyword_ids
        )
        
    except Exception as e:
        logger.error(f"Create task error: {e}")
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


@router.get("/keywords", response_model=KeywordListResponse)
async def get_keywords(
    status: Optional[str] = Query(None, description="状态筛选: pending, processing, completed, failed"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: AsyncSession = Depends(get_db)
):
    """
    查询已执行过的关键词列表
    
    - **status**: 可选，按状态筛选
    - **page**: 页码
    - **page_size**: 每页数量
    
    返回关键词列表及其状态信息。
    """
    try:
        # 构建查询
        query = select(Keyword)
        
        if status:
            query = query.where(Keyword.status == status)
        
        # 获取总数
        count_query = select(func.count(Keyword.id))
        if status:
            count_query = count_query.where(Keyword.status == status)
        
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        
        # 分页查询
        query = query.order_by(Keyword.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        
        result = await db.execute(query)
        keywords = result.scalars().all()
        
        return KeywordListResponse(
            success=True,
            total=total,
            keywords=[KeywordResponse.model_validate(kw) for kw in keywords]
        )
        
    except Exception as e:
        logger.error(f"Get keywords error: {e}")
        raise HTTPException(status_code=500, detail=f"查询关键词失败: {str(e)}")


@router.get("/result", response_model=CrawlResultResponse)
async def get_crawl_result(
    keyword: str = Query(..., description="搜索关键词"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    include_comments: bool = Query(True, description="是否包含评论"),
    include_media: bool = Query(True, description="是否包含媒体"),
    db: AsyncSession = Depends(get_db)
):
    """
    通过关键词查询详细的爬取数据
    
    - **keyword**: 搜索关键词
    - **page**: 页码
    - **page_size**: 每页数量
    - **include_comments**: 是否包含评论数据
    - **include_media**: 是否包含媒体数据
    
    返回该关键词下的所有笔记详情，包含图片URL和评论。
    """
    try:
        # 查询关键词
        kw_result = await db.execute(
            select(Keyword).where(Keyword.keyword == keyword)
        )
        kw = kw_result.scalar_one_or_none()
        
        if not kw:
            raise HTTPException(status_code=404, detail=f"未找到关键词: {keyword}")
        
        # 构建笔记查询
        query = select(Note).where(Note.keyword_id == kw.id)
        
        if include_comments:
            query = query.options(selectinload(Note.comments))
        if include_media:
            query = query.options(selectinload(Note.media))
        
        query = query.order_by(Note.comments_count.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        
        result = await db.execute(query)
        notes = result.scalars().unique().all()
        
        # 获取笔记总数
        count_result = await db.execute(
            select(func.count(Note.id)).where(Note.keyword_id == kw.id)
        )
        total_notes = count_result.scalar() or 0
        
        # 构建响应
        notes_response = []
        for note in notes:
            note_resp = NoteResponse(
                id=note.id,
                xhs_note_id=note.xhs_note_id,
                title=note.title,
                content=note.content,
                author_name=note.author_name,
                author_id=note.author_id,
                likes_count=note.likes_count,
                collects_count=note.collects_count,
                comments_count=note.comments_count,
                share_count=note.share_count,
                publish_time=note.publish_time,
                note_type=note.note_type,
                note_url=note.note_url,
                cover_url=note.cover_url,
                crawl_status=note.crawl_status,
                created_at=note.created_at,
                media=[MediaResponse.model_validate(m) for m in note.media] if include_media else [],
                comments=[CommentResponse.model_validate(c) for c in note.comments] if include_comments else [],
            )
            notes_response.append(note_resp)
        
        return CrawlResultResponse(
            success=True,
            keyword=keyword,
            keyword_status=kw.status,
            total_notes=total_notes,
            notes=notes_response
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get result error: {e}")
        raise HTTPException(status_code=500, detail=f"查询结果失败: {str(e)}")


@router.get("/task/status")
async def get_task_status(
    keyword_id: Optional[int] = Query(None, description="关键词ID"),
    db: AsyncSession = Depends(get_db)
):
    """
    查询任务状态统计
    
    返回各状态的任务数量。
    """
    try:
        from app.models import CrawlTask
        
        # 构建查询
        query = select(
            CrawlTask.status,
            func.count(CrawlTask.id).label("count")
        )
        
        if keyword_id:
            query = query.where(CrawlTask.keyword_id == keyword_id)
        
        query = query.group_by(CrawlTask.status)
        
        result = await db.execute(query)
        status_counts = {row.status: row.count for row in result}
        
        return {
            "success": True,
            "status_counts": status_counts,
            "total": sum(status_counts.values())
        }
        
    except Exception as e:
        logger.error(f"Get task status error: {e}")
        raise HTTPException(status_code=500, detail=f"查询任务状态失败: {str(e)}")
