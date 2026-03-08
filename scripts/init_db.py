"""Create DB tables (use Alembic in production). Run from repo root: python -m scripts.init_db"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.session import Base, get_async_engine
from sqlalchemy import text


async def main():
    engine = get_async_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
