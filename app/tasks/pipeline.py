"""
Single-message pipeline: classify -> policy -> generate draft -> save candidate / spam log.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.constants import ContentCategory, MessageSource, PolicyAction, ReplyCandidateStatus
from app.db.models import Message
from app.services.audit_service import AuditService
from app.services.classifier_service import ClassifierService
from app.services.fan_priority_service import FanPriorityService
from app.services.policy_engine import PolicyEngine, PolicyInput
from app.services.rag_service import RAGService
from app.services.reply_generator import ReplyGenerator

logger = logging.getLogger(__name__)


async def process_one_message(
    db: AsyncSession,
    message: Message,
    *,
    classifier: ClassifierService | None = None,
    fan_service: FanPriorityService | None = None,
    policy_engine: PolicyEngine | None = None,
    rag: RAGService | None = None,
    reply_gen: ReplyGenerator | None = None,
    audit: AuditService | None = None,
) -> None:
    """Classify message, run policy, generate draft if needed, write classification + candidate or spam log. Mark message processed_at."""
    classifier = classifier or ClassifierService()
    fan_service = fan_service or FanPriorityService()
    policy_engine = policy_engine or PolicyEngine()
    rag = rag or RAGService()
    reply_gen = reply_gen or ReplyGenerator(rag_service=rag)
    audit_svc = audit or AuditService()

    # Classify
    classification = classifier.classify(message.content, use_llm=bool(settings.openai_api_key))
    cr = await audit_svc.save_classification(
        db,
        message_id=message.id,
        category=classification.category,
        confidence=classification.confidence,
        should_reply=classification.should_reply,
        toxicity_score=classification.toxicity_score,
        reason=classification.reason,
        raw_output=classification.raw_output,
    )

    # Spam -> log only
    if classification.category == ContentCategory.SPAM.value:
        await audit_svc.save_spam_log(
            db,
            message_id=message.id,
            external_message_id=message.external_id,
            external_user_id=message.external_user_id,
            content=message.content,
            username=None,
            video_id=str(message.video_id) if message.video_id else None,
            raw_json=message.raw_json,
            detected_reason=classification.reason,
        )
        message.processed_at = datetime.now(timezone.utc)
        return

    # Fan score
    fan_info = await fan_service.get_fan_info(db, message.external_user_id)

    # Policy
    inp = PolicyInput(
        source_type=message.source_type,
        category=classification.category,
        fan_score=fan_info.fan_score,
        review_mode=settings.review_mode,
        comment_id=message.external_id,
        user_id=message.external_user_id,
    )
    out = policy_engine.evaluate(inp)

    # Skip / log_only (spam already handled)
    if out.action == PolicyAction.SKIP.value:
        message.processed_at = datetime.now(timezone.utc)
        return

    # Reply or review: generate draft and save candidate
    draft = ""
    if out.action in (PolicyAction.REPLY.value, PolicyAction.REVIEW.value):
        draft = reply_gen.generate(
            category=classification.category,
            message_content=message.content,
            context_chunks=None,
            use_llm=bool(settings.openai_api_key),
        )

    status = ReplyCandidateStatus.PENDING.value if settings.review_mode else ReplyCandidateStatus.PENDING.value
    await audit_svc.save_reply_candidate(
        db,
        message_id=message.id,
        classification_result_id=cr.id,
        action=out.action,
        priority_score=out.priority_score,
        draft_content=draft,
        policy_reason=out.reason,
        status=status,
    )
    message.processed_at = datetime.now(timezone.utc)


async def get_unprocessed_messages(db: AsyncSession, limit: int = 50) -> list[Message]:
    r = await db.execute(
        select(Message).where(Message.processed_at.is_(None)).order_by(Message.created_at.asc()).limit(limit)
    )
    return list(r.scalars().all())


async def run_pipeline(db: AsyncSession, limit: int = 50) -> int:
    """Process up to `limit` unprocessed messages. Returns count processed."""
    messages = await get_unprocessed_messages(db, limit=limit)
    for msg in messages:
        try:
            await process_one_message(db, msg)
        except Exception as e:
            logger.exception("Pipeline failed for message %s: %s", msg.id, e)
    return len(messages)
