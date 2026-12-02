
"""Sentence Transformers vector embedding service."""

import logging
from typing import List, Optional

import numpy as np

logger = logging.getLogger("documind.embedding")


class EmbeddingService:
    """Generates normalized dense vector embeddings using Sentence Transformers."""

    DEFAULT_MODEL = "all-MiniLM-L6-v2"
    DIMENSION = 384

    def __init__(self, model_name: Optional[str] = None) -> None:
        self.model_name = model_name or self.DEFAULT_MODEL
        self._model = None

    @property
    def model(self):
        """Load SentenceTransformer only when embeddings are required."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info(
                f"Loading SentenceTransformer model: '{self.model_name}'..."
            )
            self._model = SentenceTransformer(self.model_name)
            logger.info(
                f"Loaded '{self.model_name}' (dimension={self.DIMENSION})"
            )
        return self._model

    def embed_texts(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """Vectorize text strings into normalized float32 embeddings."""
        if not texts:
            return np.empty((0, self.DIMENSION), dtype=np.float32)

        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return embeddings.astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """Vectorize a query into a normalized embedding."""
        cleaned_query = query.strip()
        if not cleaned_query:
            return np.zeros((1, self.DIMENSION), dtype=np.float32)

        embedding = self.model.encode(
            [cleaned_query],
            show_progress_bar=False,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return embedding.astype(np.float32)


embedding_service = EmbeddingService()
