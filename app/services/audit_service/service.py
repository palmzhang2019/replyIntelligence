import logging
from datetime import datetime
from typing import Any, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import ContentCategory
from app.db.models import (
    ClassificationResult,
    Message,
    ReplyCandidate,
    ReplyLog,
    SpamLog,
)

logger = logging.getLogger(__name__)


class AuditService:
    """Write and query classification results, reply candidates, reply logs, spam logs."""

    async def save_classification(
        self,
        db: AsyncSession,
        message_id: int,
        category: str,
        confidence: float,
        should_reply: bool,
        toxicity_score: Optional[float] = None,
        reason: Optional[str] = None,
        raw_output: Optional[dict] = None,
    ) -> ClassificationResult:
        cr = ClassificationResult(
            message_id=message_id,
            category=category,
            confidence=confidence,
            should_reply=should_reply,
            toxicity_score=toxicity_score,
            reason=reason,
            raw_output=raw_output,
        )
        db.add(cr)
        await db.flush()
        return cr

    async def save_reply_candidate(
        self,
        db: AsyncSession,
        message_id: int,
        classification_result_id: int,
        action: str,
        priority_score: float,
        draft_content: Optional[str] = None,
        policy_reason: Optional[str] = None,
        status: str = "pending",
    ) -> ReplyCandidate:
        rc = ReplyCandidate(
            message_id=message_id,
            classification_result_id=classification_result_id,
            action=action,
            priority_score=priority_score,
            draft_content=draft_content,
            policy_reason=policy_reason,
            status=status,
        )
        db.add(rc)
        await db.flush()
        return rc

    async def save_spam_log(
        self,
        db: AsyncSession,
        message_id: int,
        external_message_id: str,
        external_user_id: str,
        content: str,
        username: Optional[str] = None,
        video_id: Optional[str] = None,
        raw_json: Optional[dict] = None,
        detected_reason: Optional[str] = None,
    ) -> SpamLog:
        sl = SpamLog(
            message_id=message_id,
            external_message_id=external_message_id,
            external_user_id=external_user_id,
            username=username,
            video_id=video_id,
            content=content,
            raw_json=raw_json,
            detected_reason=detected_reason,
            category=ContentCategory.SPAM.value,
        )
        db.add(sl)
        await db.flush()
        return sl

    async def list_spam_logs(
        self,
        db: AsyncSession,
        video_id: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[SpamLog]:
        q = select(SpamLog).order_by(SpamLog.created_at.desc()).limit(limit)
        if video_id is not None:
            q = q.where(SpamLog.video_id == video_id)
        if since is not None:
            q = q.where(SpamLog.created_at >= since)
        r = await db.execute(q)
        return list(r.scalars().all())

    async def list_reply_candidates_pending(self, db: AsyncSession, limit: int = 50) -> List[ReplyCandidate]:
        r = await db.execute(
            select(ReplyCandidate)
            .where(ReplyCandidate.status == "pending")
            .order_by(ReplyCandidate.priority_score.desc(), ReplyCandidate.created_at.asc())
            .limit(limit)
        )
        return list(r.scalars().all())

    async def list_reply_logs(
        self,
        db: AsyncSession,
        message_id: Optional[int] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[ReplyLog]:
        q = select(ReplyLog).order_by(ReplyLog.created_at.desc()).limit(limit)
        if message_id is not None:
            q = q.where(ReplyLog.message_id == message_id)
        if since is not None:
            q = q.where(ReplyLog.created_at >= since)
        r = await db.execute(q)
        return list(r.scalars().all())
