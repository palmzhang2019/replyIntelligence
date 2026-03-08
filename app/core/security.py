"""
Sensitive content protection and duplicate reply detection (placeholder).
MVP: minimal checks; extend later.
"""
from typing import Optional


def should_escalate_sensitive(text: str) -> bool:
    """Placeholder: detect sensitive/high-risk content -> escalate to review."""
    # TODO: keyword / model-based check
    return False


def is_duplicate_reply(user_id: str, content: str, recent_replies: list[dict]) -> bool:
    """
    Placeholder: avoid sending highly similar content to same user.
    recent_replies: list of {"content": str} from reply_logs for this user.
    """
    if not recent_replies:
        return False
    # TODO: embedding similarity or simple string similarity
    return False
