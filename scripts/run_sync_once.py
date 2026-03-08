"""One-off sync + pipeline. Usage: python -m scripts.run_sync_once <video_id> <channel_id>"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings
from app.db.session import async_session_maker
from app.tasks.sync_comments import sync_video_comments


async def main():
    if len(sys.argv) < 3:
        print("Usage: python -m scripts.run_sync_once <video_id> <channel_id> [video_title]")
        sys.exit(1)
    video_id = sys.argv[1]
    channel_id = sys.argv[2]
    video_title = sys.argv[3] if len(sys.argv) > 3 else ""
    if not settings.youtube_api_key:
        print("Set YOUTUBE_API_KEY in .env")
        sys.exit(1)
    async with async_session_maker() as db:
        count = await sync_video_comments(
            db, video_id=video_id, channel_id=channel_id,
            video_title=video_title, run_processing=True, pipeline_limit=50,
        )
        await db.commit()
    print(f"Synced {count} comments and ran pipeline.")


if __name__ == "__main__":
    asyncio.run(main())
