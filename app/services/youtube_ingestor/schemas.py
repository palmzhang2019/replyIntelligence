from typing import Any, Optional

from pydantic import BaseModel


class IngestedComment(BaseModel):
    """Parsed comment from YouTube API, before DB persistence."""
    external_id: str
    external_user_id: str
    username: Optional[str] = None
    display_name: Optional[str] = None
    video_id: str
    content: str
    raw_json: Optional[dict[str, Any]] = None
    published_at: Optional[str] = None
