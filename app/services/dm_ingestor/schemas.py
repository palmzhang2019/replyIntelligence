from typing import Any, Optional

from pydantic import BaseModel


class DMMessage(BaseModel):
    """Unified DM/private message from any platform (YouTube placeholder; extend later)."""
    external_id: str
    external_user_id: str
    username: Optional[str] = None
    content: str
    raw_json: Optional[dict[str, Any]] = None
    received_at: Optional[str] = None
