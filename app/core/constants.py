from enum import Enum


class MessageSource(str, Enum):
    COMMENT = "comment"
    DM = "dm"


class ContentCategory(str, Enum):
    GREETING = "greeting"
    JOKE = "joke"
    QUESTION = "question"
    ATTACK = "attack"
    SPAM = "spam"
    UNKNOWN = "unknown"


class PolicyAction(str, Enum):
    REPLY = "reply"
    SKIP = "skip"
    REVIEW = "review"
    LOG_ONLY = "log_only"


class FanTier(str, Enum):
    CORE = "core"
    HIGH = "high"
    NORMAL = "normal"


class ReplyCandidateStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"


class TranscriptSourceType(str, Enum):
    MANUAL = "manual"
    API = "api"
