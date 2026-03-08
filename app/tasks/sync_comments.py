"""
Sync YouTube comments for given video(s) and optionally run pipeline.
"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.youtube_ingestor import YouTubeIngestor
from app.tasks.pipeline import run_pipeline

logger = logging.getLogger(__name__)


async def sync_video_comments(
    db: AsyncSession,
    video_id: str,
    channel_id: str,
    video_title: str = "",
    max_pages: int = 10,
    run_processing: bool = True,
    pipeline_limit: int = 50,
) -> int:
    """Fetch comments for one video, upsert to DB. If run_processing, run pipeline on new/unprocessed."""
    if not settings.youtube_api_key:
        raise ValueError("YOUTUBE_API_KEY not set")
    ingestor = YouTubeIngestor(api_key=settings.youtube_api_key)
    count = await ingestor.sync_video_comments(
        db, video_id=video_id, channel_id=channel_id, video_title=video_title,
        max_pages=max_pages, max_results_per_page=100,
    )
    if run_processing:
        await run_pipeline(db, limit=pipeline_limit)
    return count
