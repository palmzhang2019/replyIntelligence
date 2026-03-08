from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import settings
from app.db.models import Message, ReplyCandidate
from app.services.audit_service import AuditService
from app.services.reply_executor import ReplyExecutor
from app.tasks.pipeline import run_pipeline
from app.tasks.sync_comments import sync_video_comments

router = APIRouter()


class SyncBody(BaseModel):
    video_id: str
    channel_id: str
    video_title: str = ""
    max_pages: int = 10
    run_processing: bool = True
    pipeline_limit: int = 50


@router.post("/sync")
async def sync_comments(body: SyncBody, db: AsyncSession = Depends(get_db)):
    """Sync comments for a video and optionally run classification + pipeline."""
    if not settings.youtube_api_key:
        raise HTTPException(status_code=503, detail="YOUTUBE_API_KEY not set")
    count = await sync_video_comments(
        db,
        video_id=body.video_id,
        channel_id=body.channel_id,
        video_title=body.video_title,
        max_pages=body.max_pages,
        run_processing=body.run_processing,
        pipeline_limit=body.pipeline_limit,
    )
    return {"synced": count, "video_id": body.video_id}


@router.post("/pipeline")
async def run_pipeline_route(db: AsyncSession = Depends(get_db), limit: int = 50):
    """Run pipeline on unprocessed messages."""
    processed = await run_pipeline(db, limit=limit)
    return {"processed": processed}


@router.get("/candidates")
async def list_reply_candidates(db: AsyncSession = Depends(get_db), limit: int = 50):
    """List pending reply candidates for review."""
    audit = AuditService()
    items = await audit.list_reply_candidates_pending(db, limit=limit)
    out = []
    for rc in items:
        r = await db.execute(select(Message).where(Message.id == rc.message_id))
        msg = r.scalar_one_or_none()
        out.append({
            "id": rc.id,
            "message_id": rc.message_id,
            "action": rc.action,
            "priority_score": rc.priority_score,
            "draft_content": rc.draft_content,
            "policy_reason": rc.policy_reason,
            "status": rc.status,
            "created_at": rc.created_at.isoformat() if rc.created_at else None,
            "message_content": msg.content if msg else None,
            "external_id": msg.external_id if msg else None,
        })
    return {"items": out}


@router.post("/candidates/{candidate_id}/approve")
async def approve_candidate(candidate_id: int, db: AsyncSession = Depends(get_db)):
    """Approve and send reply to YouTube."""
    r = await db.execute(select(ReplyCandidate).where(ReplyCandidate.id == candidate_id))
    rc = r.scalar_one_or_none()
    if not rc:
        raise HTTPException(status_code=404, detail="Candidate not found")
    if rc.status != "pending":
        raise HTTPException(status_code=400, detail=f"Candidate status is {rc.status}")
    msg_r = await db.execute(select(Message).where(Message.id == rc.message_id))
    msg = msg_r.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    if not rc.draft_content:
        raise HTTPException(status_code=400, detail="No draft content")
    if not settings.youtube_api_key:
        raise HTTPException(status_code=503, detail="YOUTUBE_API_KEY not set")
    executor = ReplyExecutor(api_key=settings.youtube_api_key)
    log = await executor.execute(db, msg, rc.draft_content, reply_candidate_id=rc.id)
    rc.status = "sent"
    await db.flush()
    return {"ok": True, "success": log.success, "external_reply_id": log.external_reply_id}


@router.post("/candidates/{candidate_id}/reject")
async def reject_candidate(candidate_id: int, db: AsyncSession = Depends(get_db)):
    """Reject reply candidate (do not send)."""
    r = await db.execute(select(ReplyCandidate).where(ReplyCandidate.id == candidate_id))
    rc = r.scalar_one_or_none()
    if not rc:
        raise HTTPException(status_code=404, detail="Candidate not found")
    if rc.status != "pending":
        raise HTTPException(status_code=400, detail=f"Candidate status is {rc.status}")
    rc.status = "rejected"
    await db.flush()
    return {"ok": True}
