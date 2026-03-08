from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel

from app.core.constants import MessageSource, PolicyAction


class PolicyInput(BaseModel):
    source_type: str  # comment | dm
    category: str
    fan_score: Decimal = Decimal("0")
    review_mode: bool = True
    comment_id: Optional[str] = None
    user_id: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class PolicyOutput(BaseModel):
    action: str  # PolicyAction
    priority_score: float
    reason: str
