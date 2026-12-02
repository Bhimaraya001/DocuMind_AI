"""FAISS dense vector store manager with persistence and metadata mapping."""

import json
import logging
import os
from typing import Any, Dict, List, Optional
import faiss
import numpy as np
from app.models.chunk import DocumentChunk, SearchResultChunk

logger = logging.getLogger("documind.vector_store")


class VectorStoreManager:
    """Manages dense FAISS index persistence, vector insertion, and semantic similarity search."""

    INDEX_DIR = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "faiss_indexes")
    )
    INDEX_FILE = "documind_vectors.index"
    META_FILE = "documind_metadata.json"
    DIMENSION = 384

    def __init__(self) -> None:
        os.makedirs(self.INDEX_DIR, exist_ok=True)
        self.index_path = os.path.join(self.INDEX_DIR, self.INDEX_FILE)
        self.meta_path = os.path.join(self.INDEX_DIR, self.META_FILE)

        self.index: Optional[faiss.IndexFlatIP] = None
        self.metadata: List[Dict[str, Any]] = []
        self._load_or_initialize()

    def _load_or_initialize(self) -> None:
        """Load serialized index and metadata from disk, or initialize fresh."""
        if os.path.exists(self.index_path) and os.path.exists(self.meta_path):
            try:
                self.index = faiss.read_index(self.index_path)
                with open(self.meta_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
                logger.info(
                    f"Loaded FAISS index with {self.index.ntotal} vectors from disk"
                )
                return
            except Exception as e:
                logger.warning(f"Could not load existing FAISS index, creating new: {str(e)}")

        self.index = faiss.IndexFlatIP(self.DIMENSION)
        self.metadata = []

    def save(self) -> None:
        """Persist FAISS index and chunk metadata to disk."""
        if self.index is None:
            return
        try:
            faiss.write_index(self.index, self.index_path)
            with open(self.meta_path, "w", encoding="utf-8") as f:
                json.dump(self.metadata, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved FAISS index ({self.index.ntotal} vectors) to '{self.index_path}'")
        except Exception as e:
            logger.error(f"Failed to persist FAISS index: {str(e)}")

    def add_chunks(self, chunks: List[DocumentChunk], embeddings: np.ndarray) -> int:
        """Add vectorized chunks to the FAISS index and update metadata store."""
        if not chunks or embeddings.size == 0:
            return 0

        if self.index is None:
            self._load_or_initialize()

        assert embeddings.shape[1] == self.DIMENSION, f"Embedding dim must be {self.DIMENSION}"

        # Ensure float32 format
        vectors = embeddings.astype(np.float32)

        # Add to FAISS index
        self.index.add(vectors)

        # Append to metadata list maintaining 1:1 index alignment
        for chunk in chunks:
            self.metadata.append(chunk.model_dump())

        self.save()
        logger.info(f"Added {len(chunks)} vectors to FAISS. Total index count: {self.index.ntotal}")
        return len(chunks)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
    ) -> List[SearchResultChunk]:
        """Perform semantic similarity search on the FAISS index.

        Args:
            query_embedding: Normalized query vector of shape (1, 384).
            top_k: Number of most relevant chunks to return.
            document_ids: Optional list of document IDs to filter by.

        Returns:
            List of SearchResultChunk items ordered by descending cosine similarity.
        """
        if self.index is None or self.index.ntotal == 0:
            return []

        # If document filter is applied, retrieve more candidates to account for filtering
        candidates_to_fetch = min(max(top_k * 5, 20), self.index.ntotal)
        scores, indices = self.index.search(query_embedding.astype(np.float32), candidates_to_fetch)

        results: List[SearchResultChunk] = []
        doc_id_set = set(document_ids) if document_ids else None

        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.metadata):
                continue

            meta = self.metadata[idx]
            doc_id = meta["document_id"]

            # Filter by document IDs if specified
            if doc_id_set and doc_id not in doc_id_set:
                continue

            citation_tag = f"[{meta['filename']}, p. {meta['page_number']}]"
            results.append(
                SearchResultChunk(
                    chunk_id=meta["chunk_id"],
                    document_id=doc_id,
                    filename=meta["filename"],
                    page_number=meta["page_number"],
                    text=meta["text"],
                    score=float(score),
                    citation_tag=citation_tag,
                )
            )

            if len(results) >= top_k:
                break

        return results

    def delete_document_vectors(self, document_id: str) -> int:
        """Remove all vectors belonging to a document and rebuild the index."""
        if not self.metadata or self.index is None:
            return 0

        # Filter out deleted document chunks
        remaining_meta = []
        keep_indices = []
        deleted_count = 0

        for idx, meta in enumerate(self.metadata):
            if meta["document_id"] == document_id:
                deleted_count += 1
            else:
                remaining_meta.append(meta)
                keep_indices.append(idx)

        if deleted_count == 0:
            return 0

        logger.info(f"Removing {deleted_count} vectors for document '{document_id}'")

        if not remaining_meta:
            # All vectors deleted, reset index
            self.index = faiss.IndexFlatIP(self.DIMENSION)
            self.metadata = []
            self.save()
            return deleted_count

        # Reconstruct remaining vectors and re-index
        remaining_vectors = np.empty((len(keep_indices), self.DIMENSION), dtype=np.float32)
        for new_idx, old_idx in enumerate(keep_indices):
            remaining_vectors[new_idx] = self.index.reconstruct(old_idx)

        new_index = faiss.IndexFlatIP(self.DIMENSION)
        new_index.add(remaining_vectors)

        self.index = new_index
        self.metadata = remaining_meta
        self.save()

        return deleted_count

    def clear(self) -> None:
        """Reset index and purge stored files."""
        self.index = faiss.IndexFlatIP(self.DIMENSION)
        self.metadata = []
        if os.path.exists(self.index_path):
            os.remove(self.index_path)
        if os.path.exists(self.meta_path):
            os.remove(self.meta_path)


vector_store = VectorStoreManager()
