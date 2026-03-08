import logging
from typing import Any, Optional

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message, ReplyCandidate, ReplyLog

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


class ReplyExecutor:
    """Post reply to YouTube (comments.insert); log to reply_logs with retry."""

    def __init__(self, api_key: str):
        self._youtube = build("youtube", "v3", developerKey=api_key)

    def _get_parent_id(self, message: Message) -> Optional[str]:
        """For top-level comment reply, parent is the comment thread id. YouTube uses comment id as thread id for top-level."""
        return message.external_id

    def post_comment_reply(
        self,
        parent_comment_id: str,
        text: str,
    ) -> tuple[bool, Optional[str], int, Optional[dict]]:
        """Post reply to a comment. Returns (success, external_reply_id, status_code, raw_response)."""
        body = {
            "snippet": {
                "parentId": parent_comment_id,
                "textOriginal": text,
            }
        }
        for attempt in range(MAX_RETRIES):
            try:
                r = self._youtube.comments().insert(part="snippet", body=body).execute()
                reply_id = (r.get("id") or "").strip()
                return True, reply_id or None, 200, r
            except HttpError as e:
                status_code = e.resp.status if e.resp else 0
                logger.warning("YouTube comments.insert attempt %s failed: %s", attempt + 1, e)
                if attempt == MAX_RETRIES - 1:
                    return False, None, status_code, {"error": str(e)}
            except Exception as e:
                logger.exception("Reply post failed: %s", e)
                return False, None, 0, {"error": str(e)}
        return False, None, 0, None

    async def execute(
        self,
        db: AsyncSession,
        message: Message,
        draft_content: str,
        reply_candidate_id: Optional[int] = None,
    ) -> ReplyLog:
        """Post reply and create ReplyLog."""
        parent_id = self._get_parent_id(message)
        if not parent_id:
            log = ReplyLog(
                reply_candidate_id=reply_candidate_id,
                message_id=message.id,
                success=False,
                status_code=400,
                raw_response={"error": "no_parent_id"},
            )
            db.add(log)
            await db.flush()
            return log
        success, ext_id, status_code, raw = self.post_comment_reply(parent_id, draft_content)
        log = ReplyLog(
            reply_candidate_id=reply_candidate_id,
            message_id=message.id,
            external_reply_id=ext_id,
            success=success,
            status_code=status_code,
            raw_response=raw,
        )
        db.add(log)
        await db.flush()
        return log
