import logging
from typing import List

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Embed text list; uses sentence-transformers by default or OpenAI if embedding_model == 'openai'."""

    def __init__(self):
        self._model = None
        self._model_name = settings.embedding_model

    def _get_model(self):
        if self._model is None:
            if (settings.embedding_model or "").lower() == "openai":
                self._model = "openai"
            else:
                try:
                    from sentence_transformers import SentenceTransformer
                    self._model = SentenceTransformer(settings.embedding_model)
                except Exception as e:
                    logger.warning("sentence_transformers load failed: %s, falling back to openai if key set", e)
                    if settings.openai_api_key:
                        self._model = "openai"
                    else:
                        raise
        return self._model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Return list of embedding vectors (same order as texts)."""
        if not texts:
            return []
        model = self._get_model()
        if model == "openai":
            return self._embed_openai(texts)
        return model.encode(texts, convert_to_numpy=True).tolist()

    def _embed_openai(self, texts: List[str]) -> List[List[float]]:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        r = client.embeddings.create(
            model="text-embedding-3-small",
            input=texts,
        )
        by_idx = {e.index: e.embedding for e in r.data}
        return [by_idx[i] for i in range(len(texts))]

    @property
    def dimension(self) -> int:
        """Embedding dimension (for Chroma)."""
        model = self._get_model()
        if model == "openai":
            return 1536
        return model.get_sentence_embedding_dimension()
