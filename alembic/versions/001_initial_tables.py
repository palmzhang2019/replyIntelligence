"""Initial tables: videos, transcript_chunks, users, messages, classification_results, reply_candidates, reply_logs, spam_logs.

Revision ID: 001
Revises:
Create Date: 2025-03-08

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "videos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("channel_id", sa.String(), nullable=False),
        sa.Column("external_video_id", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("publish_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_videos_channel_id"), "videos", ["channel_id"], unique=False)
    op.create_index(op.f("ix_videos_external_video_id"), "videos", ["external_video_id"], unique=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("external_user_id", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=True),
        sa.Column("display_name", sa.String(), nullable=True),
        sa.Column("comment_count_90d", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comment_count_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("video_count_commented", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_comment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_core_fan", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("fan_tier", sa.String(), nullable=False, server_default="normal"),
        sa.Column("fan_score", sa.Numeric(10, 4), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_external_user_id"), "users", ["external_user_id"], unique=True)

    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_type", sa.String(), nullable=False),
        sa.Column("external_id", sa.String(), nullable=False),
        sa.Column("external_user_id", sa.String(), nullable=False),
        sa.Column("video_id", sa.Integer(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("raw_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_id", "source_type", name="uq_messages_external_source"),
    )
    op.create_index(op.f("ix_messages_external_id"), "messages", ["external_id"], unique=False)
    op.create_index(op.f("ix_messages_external_user_id"), "messages", ["external_user_id"], unique=False)
    op.create_index("ix_messages_processed_at", "messages", ["processed_at"], unique=False)
    op.create_index("ix_messages_video_created", "messages", ["video_id", "created_at"], unique=False)

    op.create_table(
        "transcript_chunks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("video_id", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(), nullable=False, server_default="manual"),
        sa.Column("publish_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "classification_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("should_reply", sa.Boolean(), nullable=False),
        sa.Column("toxicity_score", sa.Float(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("raw_output", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_classification_results_message_id", "classification_results", ["message_id"], unique=False)

    op.create_table(
        "reply_candidates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("classification_result_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("draft_content", sa.Text(), nullable=True),
        sa.Column("policy_reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["classification_result_id"], ["classification_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reply_candidates_message_id", "reply_candidates", ["message_id"], unique=False)
    op.create_index("ix_reply_candidates_status", "reply_candidates", ["status"], unique=False)

    op.create_table(
        "reply_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("reply_candidate_id", sa.Integer(), nullable=True),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("external_reply_id", sa.String(), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("raw_response", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reply_candidate_id"], ["reply_candidates.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "spam_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("external_message_id", sa.String(), nullable=False),
        sa.Column("external_user_id", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=True),
        sa.Column("video_id", sa.String(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("raw_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("detected_reason", sa.Text(), nullable=True),
        sa.Column("category", sa.String(), nullable=False, server_default="spam"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_spam_logs_created_at", "spam_logs", ["created_at"], unique=False)
    op.create_index("ix_spam_logs_external_user_id", "spam_logs", ["external_user_id"], unique=False)
    op.create_index("ix_spam_logs_video_id", "spam_logs", ["video_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_spam_logs_video_id", table_name="spam_logs")
    op.drop_index("ix_spam_logs_external_user_id", table_name="spam_logs")
    op.drop_index("ix_spam_logs_created_at", table_name="spam_logs")
    op.drop_table("spam_logs")
    op.drop_table("reply_logs")
    op.drop_index("ix_reply_candidates_status", table_name="reply_candidates")
    op.drop_index("ix_reply_candidates_message_id", table_name="reply_candidates")
    op.drop_table("reply_candidates")
    op.drop_index("ix_classification_results_message_id", table_name="classification_results")
    op.drop_table("classification_results")
    op.drop_table("transcript_chunks")
    op.drop_index("ix_messages_video_created", table_name="messages")
    op.drop_index("ix_messages_processed_at", table_name="messages")
    op.drop_index(op.f("ix_messages_external_user_id"), table_name="messages")
    op.drop_index(op.f("ix_messages_external_id"), table_name="messages")
    op.drop_table("messages")
    op.drop_index(op.f("ix_users_external_user_id"), table_name="users")
    op.drop_table("users")
    op.drop_index(op.f("ix_videos_external_video_id"), table_name="videos")
    op.drop_index(op.f("ix_videos_channel_id"), table_name="videos")
    op.drop_table("videos")
