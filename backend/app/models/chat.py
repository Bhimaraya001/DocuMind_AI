"""Chat, query request, and citation schemas for DocuMind AI RAG."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator
from app.models.chunk import SearchResultChunk


class CitationItem(BaseModel):
    """An individual verifiable page-level citation."""

    document_id: Optional[str] = Field(
        default=None, description="Matched source document ID from retrieved metadata"
    )
    chunk_id: Optional[str] = Field(
        default=None, description="Matched source chunk ID from retrieved metadata"
    )
    filename: str = Field(description="Referenced document name")
    page_number: int = Field(description="Referenced 1-indexed page number")
    tag: str = Field(description="Inline citation tag, e.g. [Document.pdf, p. 3]")
    snippet: Optional[str] = Field(default=None, description="Matched source text snippet")
    is_verified: bool = Field(default=True, description="True if source and page matched retrieved context")
    rejection_reason: Optional[str] = Field(
        default=None, description="Validation failure reason when is_verified is False"
    )


class CitationValidationResult(BaseModel):
    """Structured answer and citation validation output."""

    answer: str = Field(description="Generated answer text")
    citations: List[CitationItem] = Field(
        default_factory=list,
        description="Verified citations matching retrieved source metadata",
    )
    rejected_citations: List[CitationItem] = Field(
        default_factory=list,
        description="Citations flagged/rejected because document or page was not in retrieved sources",
    )
    all_citations: List[CitationItem] = Field(
        default_factory=list,
        description="All extracted citations (verified and rejected) in appearance order",
    )
    has_valid_citations: bool = Field(
        default=False,
        description="True when at least one citation matched retrieved sources",
    )
    has_invalid_citations: bool = Field(
        default=False,
        description="True when one or more citations failed validation",
    )
    validation_status: str = Field(
        default="no_citations",
        description="Validation status: verified, partial, unverified, or no_citations",
    )


class QueryRequest(BaseModel):
    """User question and retrieval constraints."""

    query: str = Field(min_length=1, description="Question asked by the user")
    document_ids: Optional[List[str]] = Field(
        default=None, description="Optional document IDs to scope the search"
    )
    top_k: int = Field(default=5, ge=1, le=20, description="Number of source passages to retrieve")
    session_id: Optional[str] = Field(default=None, description="Conversation session ID")


class QueryResponse(BaseModel):
    """Grounded AI answer with source citations."""

    query: str
    answer: str
    citations: List[CitationItem] = Field(default_factory=list)
    rejected_citations: List[CitationItem] = Field(default_factory=list)
    validation_status: str = Field(default="no_citations")
    model_used: Optional[str] = Field(default=None)
    sources: List[SearchResultChunk] = Field(default_factory=list)
    session_id: Optional[str] = None


class AskRequest(BaseModel):
    """Validated single-document question request for POST /api/v1/chat/ask."""

    document_id: str = Field(min_length=1, description="Target document ID")
    question: str = Field(min_length=1, max_length=2000, description="Question to ask about the document")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of source passages to retrieve")

    @field_validator("document_id", "question")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class AskResponse(BaseModel):
    """Structured question-answer payload with verified citations and source metadata."""

    document_id: str
    question: str
    answer: str
    citations: List[CitationItem] = Field(default_factory=list)
    rejected_citations: List[CitationItem] = Field(default_factory=list)
    validation_status: str = Field(default="no_citations")
    model_used: Optional[str] = Field(default=None)
    sources: List[SearchResultChunk] = Field(default_factory=list)
