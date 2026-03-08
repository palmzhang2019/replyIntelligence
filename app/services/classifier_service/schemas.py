from typing import Optional

from pydantic import BaseModel

from app.core.constants import ContentCategory


class ClassificationOutput(BaseModel):
    category: str  # ContentCategory value
    confidence: float
    should_reply: bool
    toxicity_score: Optional[float] = None
    reason: Optional[str] = None
    raw_output: Optional[dict] = None
