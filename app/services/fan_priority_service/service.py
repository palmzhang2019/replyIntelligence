from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import FanTier
from app.db.models import Message, User
from app.services.fan_priority_service.schemas import FanInfo


def _compute_fan_score(
    comment_count_90d: int,
    comment_count_total: int,
    video_count_commented: int,
    last_comment_at: datetime | None,
    is_core_fan: bool,
) -> Decimal:
    """Score: core bonus + 90d weight + total weight + video diversity + recency."""
    score = Decimal("0")
    if is_core_fan:
        score += Decimal("100")
    score += Decimal(str(min(comment_count_90d * 2, 50)))
    score += Decimal(str(min(comment_count_total, 30)))
    score += Decimal(str(min(video_count_commented * 2, 20)))
    if last_comment_at:
        days_ago = (datetime.now(timezone.utc) - last_comment_at.replace(tzinfo=timezone.utc)).days
        if days_ago <= 7:
            score += Decimal("10")
        elif days_ago <= 30:
            score += Decimal("5")
    return score


def _tier_from_score(score: Decimal, is_core_fan: bool) -> str:
    if is_core_fan:
        return FanTier.CORE.value
    if score >= 50:
        return FanTier.HIGH.value
    return FanTier.NORMAL.value


class FanPriorityService:
    """Compute and persist fan_score / fan_tier for users based on comment activity."""

    async def get_or_create_user(self, db: AsyncSession, external_user_id: str) -> User:
        r = await db.execute(select(User).where(User.external_user_id == external_user_id))
        u = r.scalar_one_or_none()
        if u:
            return u
        u = User(external_user_id=external_user_id)
        db.add(u)
        await db.flush()
        return u

    async def refresh_user_stats(self, db: AsyncSession, external_user_id: str) -> User:
        """Recalc comment_count_90d, comment_count_total, video_count_commented, last_comment_at from messages."""
        user = await self.get_or_create_user(db, external_user_id)
        cutoff_90 = datetime.now(timezone.utc) - timedelta(days=90)

        # Count messages (comments) for this user
        total = await db.execute(
            select(func.count(Message.id)).where(Message.external_user_id == external_user_id)
        )
        comment_count_total = total.scalar() or 0

        recent = await db.execute(
            select(func.count(Message.id)).where(
                Message.external_user_id == external_user_id,
                Message.created_at >= cutoff_90,
            )
        )
        comment_count_90d = recent.scalar() or 0

        videos = await db.execute(
            select(func.count(func.distinct(Message.video_id))).where(
                Message.external_user_id == external_user_id,
                Message.video_id.isnot(None),
            )
        )
        video_count_commented = videos.scalar() or 0

        last_ts = await db.execute(
            select(func.max(Message.created_at)).where(Message.external_user_id == external_user_id)
        )
        last_comment_at = last_ts.scalar()

        user.comment_count_90d = comment_count_90d
        user.comment_count_total = comment_count_total
        user.video_count_commented = video_count_commented
        user.last_comment_at = last_comment_at
        user.fan_score = _compute_fan_score(
            comment_count_90d,
            comment_count_total,
            video_count_commented,
            last_comment_at,
            user.is_core_fan,
        )
        user.fan_tier = _tier_from_score(user.fan_score, user.is_core_fan)
        await db.flush()
        return user

    async def get_fan_info(self, db: AsyncSession, external_user_id: str) -> FanInfo:
        """Get FanInfo for user; refresh stats if needed (or call refresh_user_stats first)."""
        user = await self.get_or_create_user(db, external_user_id)
        if user.updated_at and (datetime.now(timezone.utc) - user.updated_at.replace(tzinfo=timezone.utc)).seconds < 300:
            pass
        else:
            user = await self.refresh_user_stats(db, external_user_id)
        return FanInfo(
            external_user_id=user.external_user_id,
            fan_score=user.fan_score,
            fan_tier=user.fan_tier,
            comment_count_90d=user.comment_count_90d,
            comment_count_total=user.comment_count_total,
            video_count_commented=user.video_count_commented,
            is_core_fan=user.is_core_fan,
        )
