from decimal import Decimal
import hashlib

from app.core.config import settings
from app.core.constants import ContentCategory, MessageSource, PolicyAction
from app.services.policy_engine.schemas import PolicyInput, PolicyOutput


def should_reply_greeting_one_third(comment_id: str, user_id: str, salt: str) -> bool:
    """Stable 1/3 sampling: same (comment_id, user_id) always gets same result."""
    raw = f"{comment_id}|{user_id}|{salt}"
    h = int(hashlib.sha256(raw.encode()).hexdigest(), 16)
    return (h % 3) == 0


class PolicyEngine:
    """Decide action (reply/skip/review/log_only) from source_type, category, fan_score, review_mode."""

    def evaluate(self, inp: PolicyInput) -> PolicyOutput:
        cat = (inp.category or "").lower()
        src = (inp.source_type or "").lower()

        # Spam -> log_only
        if cat == ContentCategory.SPAM.value:
            return PolicyOutput(
                action=PolicyAction.LOG_ONLY.value,
                priority_score=0.0,
                reason="spam_log_only",
            )
        # Attack -> skip
        if cat == ContentCategory.ATTACK.value:
            return PolicyOutput(
                action=PolicyAction.SKIP.value,
                priority_score=0.0,
                reason="attack_skip",
            )
        # Unknown -> review
        if cat == ContentCategory.UNKNOWN.value:
            return PolicyOutput(
                action=PolicyAction.REVIEW.value,
                priority_score=0.5,
                reason="unknown_review",
            )

        # Comment rules
        if src == MessageSource.COMMENT.value:
            if cat == ContentCategory.GREETING.value:
                if inp.comment_id and inp.user_id:
                    if not should_reply_greeting_one_third(
                        inp.comment_id, inp.user_id, settings.greeting_sample_salt
                    ):
                        return PolicyOutput(
                            action=PolicyAction.SKIP.value,
                            priority_score=0.0,
                            reason="greeting_1_3_not_selected",
                        )
                return PolicyOutput(
                    action=PolicyAction.REPLY.value,
                    priority_score=1.0 + float(inp.fan_score) * 0.01,
                    reason="greeting_reply",
                )
            if cat == ContentCategory.JOKE.value:
                priority = 2.0 + float(inp.fan_score) * 0.02
                return PolicyOutput(
                    action=PolicyAction.REPLY.value,
                    priority_score=priority,
                    reason="joke_prioritize_fans",
                )
            if cat == ContentCategory.QUESTION.value:
                return PolicyOutput(
                    action=PolicyAction.REPLY.value,
                    priority_score=3.0 + float(inp.fan_score) * 0.01,
                    reason="question_priority",
                )

        # DM rules: greeting, joke, question -> reply; unknown already handled
        if src == MessageSource.DM.value:
            if cat in (ContentCategory.GREETING.value, ContentCategory.JOKE.value, ContentCategory.QUESTION.value):
                return PolicyOutput(
                    action=PolicyAction.REPLY.value,
                    priority_score=2.0 + float(inp.fan_score) * 0.01,
                    reason="dm_reply",
                )

        # Fallback
        return PolicyOutput(
            action=PolicyAction.REVIEW.value,
            priority_score=0.5,
            reason="fallback_review",
        )
