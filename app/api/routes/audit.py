from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.services.audit_service import AuditService

router = APIRouter()


@router.get("/spam")
async def list_spam_logs(
    db: AsyncSession = Depends(get_db),
    video_id: Optional[str] = Query(None),
    since: Optional[datetime] = Query(None),
    limit: int = Query(100, le=500),
):
    """List spam logs (comment_id, user_id, username, video_id, content, created_at, etc.)."""
    audit = AuditService()
    items = await audit.list_spam_logs(db, video_id=video_id, since=since, limit=limit)
    return {
        "items": [
            {
                "id": sl.id,
                "message_id": sl.message_id,
                "external_message_id": sl.external_message_id,
                "external_user_id": sl.external_user_id,
                "username": sl.username,
                "video_id": sl.video_id,
                "content": sl.content,
                "detected_reason": sl.detected_reason,
                "created_at": sl.created_at.isoformat() if sl.created_at else None,
            }
            for sl in items
        ]
    }


@router.get("/reply-logs")
async def list_reply_logs(
    db: AsyncSession = Depends(get_db),
    message_id: Optional[int] = Query(None),
    since: Optional[datetime] = Query(None),
    limit: int = Query(100, le=500),
):
    """List reply send logs."""
    audit = AuditService()
    items = await audit.list_reply_logs(db, message_id=message_id, since=since, limit=limit)
    return {
        "items": [
            {
                "id": rl.id,
                "reply_candidate_id": rl.reply_candidate_id,
                "message_id": rl.message_id,
                "external_reply_id": rl.external_reply_id,
                "success": rl.success,
                "status_code": rl.status_code,
                "created_at": rl.created_at.isoformat() if rl.created_at else None,
            }
            for rl in items
        ]
    }
