import logging
from typing import Any, Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MessageSource
from app.db.models import Message, Video
from app.services.youtube_ingestor.schemas import IngestedComment

logger = logging.getLogger(__name__)


class YouTubeIngestor:
    """Fetch YouTube comments via commentThreads.list and persist to messages."""

    def __init__(self, api_key: str):
        self._api_key = api_key
        self._youtube = build("youtube", "v3", developerKey=api_key)

    def _list_comment_threads(
        self,
        *,
        video_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        order: str = "time",
        max_results: int = 100,
        page_token: Optional[str] = None,
        text_format: str = "plainText",
    ) -> dict[str, Any]:
        part = ["id", "snippet"]
        request_kwargs: dict[str, Any] = {
            "part": part,
            "maxResults": min(max_results, 100),
            "order": order,
            "textFormat": text_format,
        }
        if video_id:
            request_kwargs["videoId"] = video_id
        elif channel_id:
            request_kwargs["allThreadsRelatedToChannelId"] = channel_id
        else:
            raise ValueError("Provide either video_id or channel_id")
        if page_token:
            request_kwargs["pageToken"] = page_token

        return self._youtube.commentThreads().list(**request_kwargs).execute()

    def _parse_comment_thread(self, item: dict[str, Any], video_id: str) -> IngestedComment:
        snippet = item["snippet"]["topLevelComment"]["snippet"]
        comment_id = item["snippet"]["topLevelComment"]["id"]
        return IngestedComment(
            external_id=comment_id,
            external_user_id=(snippet.get("authorChannelId") or {}).get("value") or snippet.get("authorChannelId") or comment_id,
            username=snippet.get("authorDisplayName"),
            display_name=snippet.get("authorDisplayName"),
            video_id=video_id,
            content=(snippet.get("textDisplay") or snippet.get("textOriginal") or "").strip(),
            raw_json=item,
            published_at=snippet.get("publishedAt"),
        )

    def fetch_comments_for_video(
        self,
        video_id: str,
        max_results: int = 100,
        page_token: Optional[str] = None,
    ) -> tuple[list[IngestedComment], Optional[str]]:
        """Fetch one page of comment threads for a video. Returns (comments, next_page_token)."""
        try:
            response = self._list_comment_threads(
                video_id=video_id,
                max_results=max_results,
                page_token=page_token,
            )
        except HttpError as e:
            logger.exception("YouTube API error listing comments for video %s: %s", video_id, e)
            raise

        items = response.get("items", [])
        next_token = response.get("nextPageToken")
        comments = [self._parse_comment_thread(it, video_id) for it in items]
        return comments, next_token

    def fetch_comments_for_channel(
        self,
        channel_id: str,
        max_results: int = 100,
        page_token: Optional[str] = None,
    ) -> tuple[list[tuple[IngestedComment, str]], Optional[str]]:
        """Fetch comment threads for channel (all videos). Returns (list of (comment, video_id), next_page_token)."""
        try:
            response = self._list_comment_threads(
                channel_id=channel_id,
                max_results=max_results,
                page_token=page_token,
            )
        except HttpError as e:
            logger.exception("YouTube API error listing comments for channel %s: %s", channel_id, e)
            raise

        items = response.get("items", [])
        next_token = response.get("nextPageToken")
        result: list[tuple[IngestedComment, str]] = []
        for it in items:
            vid = (it.get("snippet") or {}).get("videoId") or ""
            if vid:
                result.append((self._parse_comment_thread(it, vid), vid))
        return result, next_token

    async def ensure_video_exists(self, db: AsyncSession, video_id: str, channel_id: str, title: str = "") -> int:
        """Get or create video row; return video.id."""
        r = await db.execute(select(Video).where(Video.external_video_id == video_id))
        row = r.scalar_one_or_none()
        if row:
            return row.id
        video = Video(
            channel_id=channel_id,
            external_video_id=video_id,
            title=title or video_id,
        )
        db.add(video)
        await db.flush()
        return video.id

    async def upsert_comment(self, db: AsyncSession, c: IngestedComment, video_db_id: int) -> Message:
        """Insert or skip if external_id+source_type already exists. Return Message."""
        r = await db.execute(
            select(Message).where(
                Message.external_id == c.external_id,
                Message.source_type == MessageSource.COMMENT.value,
            )
        )
        existing = r.scalar_one_or_none()
        if existing:
            return existing
        msg = Message(
            source_type=MessageSource.COMMENT.value,
            external_id=c.external_id,
            external_user_id=c.external_user_id,
            video_id=video_db_id,
            content=c.content,
            raw_json=c.raw_json,
        )
        db.add(msg)
        await db.flush()
        return msg

    async def sync_video_comments(
        self,
        db: AsyncSession,
        video_id: str,
        channel_id: str,
        video_title: str = "",
        max_pages: int = 10,
        max_results_per_page: int = 100,
    ) -> int:
        """Fetch comments for one video and upsert into messages. Returns count of new + existing processed."""
        video_db_id = await self.ensure_video_exists(db, video_id, channel_id, video_title)
        total = 0
        page_token: Optional[str] = None
        for _ in range(max_pages):
            comments, page_token = self.fetch_comments_for_video(
                video_id=video_id,
                max_results=max_results_per_page,
                page_token=page_token,
            )
            for c in comments:
                await self.upsert_comment(db, c, video_db_id)
                total += 1
            if not page_token:
                break
        return total
