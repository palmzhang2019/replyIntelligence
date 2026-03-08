import logging
from pathlib import Path
from typing import Any, List

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import settings
from app.services.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)

COLLECTION_NAME = "transcript_chunks"


class RAGService:
    """Chroma-based retrieval for transcript chunks. Metadata: video_id, video_title, publish_date, chunk_index, source_type."""

    def __init__(self, persist_dir: str | None = None):
        self.persist_dir = Path(persist_dir or settings.chroma_persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._embedding = EmbeddingService()

    def _get_collection(self):
        return self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"description": "Transcript chunks for RAG"},
        )

    def add_document(self, doc_id: str, text: str, metadata: dict[str, Any]) -> None:
        """Add one chunk to Chroma (embedding is computed here)."""
        coll = self._get_collection()
        vec = self._embedding.embed_texts([text])[0]
        # Chroma expects metadata values to be str, int, float or bool
        meta_flat = {k: (v if isinstance(v, (str, int, float, bool)) else str(v)) for k, v in metadata.items()}
        coll.upsert(ids=[doc_id], documents=[text], metadatas=[meta_flat], embeddings=[vec])

    def add_documents_batch(self, ids: List[str], texts: List[str], metadatas: List[dict]) -> None:
        """Batch upsert."""
        if not ids:
            return
        vecs = self._embedding.embed_texts(texts)
        coll = self._get_collection()
        meta_flat = [
            {k: (v if isinstance(v, (str, int, float, bool)) else str(v)) for k, v in m.items()}
            for m in metadatas
        ]
        coll.upsert(ids=ids, documents=texts, metadatas=meta_flat, embeddings=vecs)

    def retrieve(self, query: str, top_k: int = 5, where: dict | None = None) -> List[dict]:
        """Return list of {document, metadata, distance}."""
        coll = self._get_collection()
        qvec = self._embedding.embed_texts([query])[0]
        res = coll.query(
            query_embeddings=[qvec],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        out: List[dict] = []
        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]
        for i in range(len(docs)):
            out.append({
                "document": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "distance": dists[i] if i < len(dists) else 0.0,
            })
        return out
