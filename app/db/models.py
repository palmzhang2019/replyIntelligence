from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import (
    ContentCategory,
    FanTier,
    MessageSource,
    PolicyAction,
    ReplyCandidateStatus,
    TranscriptSourceType,
)
from app.db.session import Base


class Video(Base):
    __tablename__ = "videos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    channel_id: Mapped[str] = mapped_column(nullable=False, index=True)
    external_video_id: Mapped[str] = mapped_column(nullable=False, index=True, unique=True)
    title: Mapped[str] = mapped_column(nullable=False)
    publish_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), onupdate=text("now()"))

    transcript_chunks: Mapped[list["TranscriptChunk"]] = relationship(back_populates="video", cascade="all, delete-orphan")
    messages: Mapped[list["Message"]] = relationship(back_populates="video", foreign_keys="Message.video_id")


class TranscriptChunk(Base):
    __tablename__ = "transcript_chunks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    video_id: Mapped[int] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_index: Mapped[int] = mapped_column(nullable=False)
    source_type: Mapped[str] = mapped_column(nullable=False, default=TranscriptSourceType.MANUAL.value)
    publish_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    video: Mapped["Video"] = relationship(back_populates="transcript_chunks")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    external_user_id: Mapped[str] = mapped_column(nullable=False, unique=True, index=True)
    username: Mapped[Optional[str]] = mapped_column(nullable=True)
    display_name: Mapped[Optional[str]] = mapped_column(nullable=True)
    comment_count_90d: Mapped[int] = mapped_column(nullable=False, default=0)
    comment_count_total: Mapped[int] = mapped_column(nullable=False, default=0)
    video_count_commented: Mapped[int] = mapped_column(nullable=False, default=0)
    last_comment_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_core_fan: Mapped[bool] = mapped_column(nullable=False, default=False)
    fan_tier: Mapped[str] = mapped_column(nullable=False, default=FanTier.NORMAL.value)
    fan_score: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"), onupdate=text("now()"))


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("external_id", "source_type", name="uq_messages_external_source"),
        Index("ix_messages_video_created", "video_id", "created_at"),
        Index("ix_messages_processed_at", "processed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source_type: Mapped[str] = mapped_column(nullable=False)
    external_id: Mapped[str] = mapped_column(nullable=False, index=True)
    external_user_id: Mapped[str] = mapped_column(nullable=False, index=True)
    video_id: Mapped[Optional[int]] = mapped_column(ForeignKey("videos.id", ondelete="SET NULL"), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    raw_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    video: Mapped[Optional["Video"]] = relationship(back_populates="messages", foreign_keys=[video_id])
    classification_results: Mapped[list["ClassificationResult"]] = relationship(back_populates="message", cascade="all, delete-orphan")
    reply_candidates: Mapped[list["ReplyCandidate"]] = relationship(back_populates="message", cascade="all, delete-orphan")
    reply_logs: Mapped[list["ReplyLog"]] = relationship(back_populates="message", foreign_keys="ReplyLog.message_id")
    spam_logs: Mapped[list["SpamLog"]] = relationship(back_populates="message", cascade="all, delete-orphan")


class ClassificationResult(Base):
    __tablename__ = "classification_results"
    __table_args__ = (Index("ix_classification_results_message_id", "message_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    should_reply: Mapped[bool] = mapped_column(nullable=False)
    toxicity_score: Mapped[Optional[float]] = mapped_column(nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_output: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    message: Mapped["Message"] = relationship(back_populates="classification_results")
    reply_candidates: Mapped[list["ReplyCandidate"]] = relationship(back_populates="classification_result", cascade="all, delete-orphan")


class ReplyCandidate(Base):
    __tablename__ = "reply_candidates"
    __table_args__ = (
        Index("ix_reply_candidates_message_id", "message_id"),
        Index("ix_reply_candidates_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    classification_result_id: Mapped[int] = mapped_column(ForeignKey("classification_results.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(nullable=False)
    priority_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    draft_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    policy_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(nullable=False, default=ReplyCandidateStatus.PENDING.value)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    message: Mapped["Message"] = relationship(back_populates="reply_candidates")
    classification_result: Mapped["ClassificationResult"] = relationship(back_populates="reply_candidates")
    reply_logs: Mapped[list["ReplyLog"]] = relationship(back_populates="reply_candidate", cascade="all, delete-orphan")


class ReplyLog(Base):
    __tablename__ = "reply_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reply_candidate_id: Mapped[Optional[int]] = mapped_column(ForeignKey("reply_candidates.id", ondelete="SET NULL"), nullable=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    external_reply_id: Mapped[Optional[str]] = mapped_column(nullable=True)
    success: Mapped[bool] = mapped_column(nullable=False)
    status_code: Mapped[Optional[int]] = mapped_column(nullable=True)
    raw_response: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    reply_candidate: Mapped[Optional["ReplyCandidate"]] = relationship(back_populates="reply_logs")
    message: Mapped["Message"] = relationship(back_populates="reply_logs", foreign_keys=[message_id])


class SpamLog(Base):
    __tablename__ = "spam_logs"
    __table_args__ = (
        Index("ix_spam_logs_video_id", "video_id"),
        Index("ix_spam_logs_created_at", "created_at"),
        Index("ix_spam_logs_external_user_id", "external_user_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    external_message_id: Mapped[str] = mapped_column(nullable=False, index=True)
    external_user_id: Mapped[str] = mapped_column(nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(nullable=True)
    video_id: Mapped[Optional[str]] = mapped_column(nullable=True, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    raw_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    detected_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(nullable=False, default=ContentCategory.SPAM.value)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    message: Mapped["Message"] = relationship(back_populates="spam_logs")


