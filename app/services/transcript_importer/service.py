import re
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import TranscriptSourceType
from app.db.models import Video, TranscriptChunk
from app.services.embedding_service import EmbeddingService
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)

# Chunk size in chars (rough); overlap 0 for MVP
CHUNK_SIZE = 512
CHUNK_OVERLAP = 0


def clean_text(text: str) -> str:
    """Remove extra whitespace, normalize line breaks."""
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_into_sentences(text: str) -> List[str]:
    """Simple sentence split by common punctuation."""
    text = clean_text(text)
    if not text:
        return []
    parts = re.split(r"(?<=[。！？.!?])\s*", text)
    return [p.strip() for p in parts if p.strip()]


def chunk_by_size(sentences: List[str], max_chars: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Group sentences into chunks of ~max_chars."""
    chunks: List[str] = []
    current: List[str] = []
    current_len = 0
    for s in sentences:
        if current_len + len(s) + 1 > max_chars and current:
            chunks.append(" ".join(current))
            if overlap > 0 and current:
                # keep last few sentences for overlap
                overlap_len = 0
                keep: List[str] = []
                for x in reversed(current):
                    if overlap_len + len(x) <= overlap:
                        keep.append(x)
                        overlap_len += len(x)
                    else:
                        break
                current = list(reversed(keep))
                current_len = sum(len(x) for x in current)
            else:
                current = []
                current_len = 0
        current.append(s)
        current_len += len(s) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks


class TranscriptImporter:
    """Import transcript (file or raw text), clean, chunk, persist to DB and vector store."""

    def __init__(self, db: AsyncSession, rag_service: Optional[RAGService] = None):
        self.db = db
        self.rag = rag_service or RAGService()
        self.embedding = EmbeddingService()

    async def get_or_create_video(
        self,
        external_video_id: str,
        channel_id: str,
        title: str = "",
        publish_date: Optional[datetime] = None,
    ) -> Video:
        r = await self.db.execute(select(Video).where(Video.external_video_id == external_video_id))
        v = r.scalar_one_or_none()
        if v:
            return v
        v = Video(
            channel_id=channel_id,
            external_video_id=external_video_id,
            title=title or external_video_id,
            publish_date=publish_date,
        )
        self.db.add(v)
        await self.db.flush()
        return v

    def parse_and_chunk(self, raw_text: str) -> List[str]:
        sentences = split_into_sentences(raw_text)
        return chunk_by_size(sentences, CHUNK_SIZE, CHUNK_OVERLAP)

    async def import_from_text(
        self,
        raw_text: str,
        external_video_id: str,
        channel_id: str,
        video_title: str = "",
        publish_date: Optional[datetime] = None,
        source_type: str = TranscriptSourceType.MANUAL.value,
    ) -> Tuple[Video, List[TranscriptChunk]]:
        """Import transcript from raw text: clean, chunk, save to DB and Chroma."""
        video = await self.get_or_create_video(external_video_id, channel_id, video_title, publish_date)
        chunks_text = self.parse_and_chunk(raw_text)
        chunks: List[TranscriptChunk] = []
        for i, content in enumerate(chunks_text):
            tc = TranscriptChunk(
                video_id=video.id,
                content=content,
                chunk_index=i,
                source_type=source_type,
                publish_date=video.publish_date,
            )
            self.db.add(tc)
            chunks.append(tc)
        await self.db.flush()

        # Index into Chroma
        video_title_val = video.title or external_video_id
        pub_str = video.publish_date.isoformat() if video.publish_date else ""
        for tc in chunks:
            meta = {
                "video_id": str(video.id),
                "video_title": video_title_val,
                "publish_date": pub_str,
                "chunk_index": tc.chunk_index,
                "source_type": tc.source_type,
            }
            self.rag.add_document(
                doc_id=f"tc_{tc.id}",
                text=tc.content,
                metadata=meta,
            )
        return video, chunks

    async def import_from_file(
        self,
        file_path: str | Path,
        external_video_id: str,
        channel_id: str,
        video_title: str = "",
        publish_date: Optional[datetime] = None,
    ) -> Tuple[Video, List[TranscriptChunk]]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(str(path))
        raw = path.read_text(encoding="utf-8", errors="replace")
        return await self.import_from_text(
            raw,
            external_video_id=external_video_id,
            channel_id=channel_id,
            video_title=video_title,
            publish_date=publish_date,
        )
