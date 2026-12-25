import logging
from typing import Optional

from google import genai
from google.genai import types

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Thin wrapper around the google-genai embedding API."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self._client: Optional[genai.Client] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.gemini_api_key.strip())

    @property
    def client(self) -> genai.Client:
        if not self.is_configured:
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        if self._client is None:
            self._client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._client

    def embed_documents(self, texts: list[str], batch_size: int = 50) -> list[list[float]]:
        if not texts:
            return []

        vectors: list[list[float]] = []
        config = types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=self.settings.embedding_dimension,
        )

        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            logger.info("Embedding batch %d-%d of %d", start + 1, start + len(batch), len(texts))
            response = self.client.models.embed_content(
                model=self.settings.gemini_embedding_model,
                contents=batch,
                config=config,
            )
            vectors.extend(list(item.values) for item in response.embeddings)

        return vectors

    def embed_query(self, text: str) -> list[float]:
        config = types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=self.settings.embedding_dimension,
        )
        response = self.client.models.embed_content(
            model=self.settings.gemini_embedding_model,
            contents=text,
            config=config,
        )
        return list(response.embeddings[0].values)
