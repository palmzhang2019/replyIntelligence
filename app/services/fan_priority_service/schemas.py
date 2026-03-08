from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.core.constants import FanTier


class FanInfo(BaseModel):
    external_user_id: str
    fan_score: Decimal
    fan_tier: str  # FanTier value
    comment_count_90d: int = 0
    comment_count_total: int = 0
    video_count_commented: int = 0
    is_core_fan: bool = False
