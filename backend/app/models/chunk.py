"""Chunk data models and semantic search result schemas."""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    """A semantic text chunk with strict page-level source provenance."""

    chunk_id: str = Field(description="Unique ID for this chunk (e.g. docId_p1_c0)")
    document_id: str = Field(description="Parent document ID (MongoDB ObjectId)")
    filename: str = Field(description="Original file name")
    page_number: int = Field(description="1-indexed source page number")
    chunk_index: int = Field(description="Sequential chunk index within document")
    text: str = Field(description="Passage text content")
    char_start: int = Field(default=0, description="Start character offset in page")
    char_end: int = Field(default=0, description="End character offset in page")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Custom metadata tags")


class SearchResultChunk(BaseModel):
    """Semantic search match returned by FAISS dense vector search."""

    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    text: str
    score: float = Field(description="Cosine similarity score (0.0 to 1.0)")
    citation_tag: str = Field(description="Citation format, e.g. [Report.pdf, p. 3]")
