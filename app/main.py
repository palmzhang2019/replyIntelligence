from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import audit, comments, health, transcripts
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # shutdown: close pools etc. if needed


app = FastAPI(
    title="YouTube 自动回复 AI Agent",
    description="RAG + 策略引擎的评论/私信自动回复与人工审核",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router, prefix="/api")
app.include_router(comments.router, prefix="/api/comments", tags=["comments"])
app.include_router(transcripts.router, prefix="/api/transcripts", tags=["transcripts"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
