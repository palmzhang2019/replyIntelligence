from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.services.transcript_importer import TranscriptImporter

router = APIRouter()


class ImportTextBody(BaseModel):
    external_video_id: str
    channel_id: str
    video_title: str = ""
    raw_text: str


@router.post("/import")
async def import_transcript(
    db: AsyncSession = Depends(get_db),
    external_video_id: str = Form(...),
    channel_id: str = Form(...),
    video_title: str = Form(""),
    file: UploadFile = File(...),
):
    """Import transcript from uploaded file (form: external_video_id, channel_id, video_title, file)."""
    importer = TranscriptImporter(db=db)
    content = await file.read()
    raw_text = content.decode("utf-8", errors="replace")
    video, chunks = await importer.import_from_text(
        raw_text,
        external_video_id=external_video_id,
        channel_id=channel_id,
        video_title=video_title or external_video_id,
    )
    return {
        "video_id": video.id,
        "external_video_id": video.external_video_id,
        "chunks_created": len(chunks),
    }


@router.post("/import/text")
async def import_transcript_text(body: ImportTextBody, db: AsyncSession = Depends(get_db)):
    """Import transcript from raw text (JSON body)."""
    if not body.raw_text.strip():
        raise HTTPException(status_code=400, detail="raw_text required")
    importer = TranscriptImporter(db=db)
    video, chunks = await importer.import_from_text(
        body.raw_text.strip(),
        external_video_id=body.external_video_id,
        channel_id=body.channel_id,
        video_title=body.video_title or body.external_video_id,
    )
    return {
        "video_id": video.id,
        "external_video_id": video.external_video_id,
        "chunks_created": len(chunks),
    }
