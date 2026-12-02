"""Document and page data models and validation schemas."""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    """Document processing status lifecycle."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class FileType(str, Enum):
    """Supported document formats."""

    PDF = "pdf"
    DOCX = "docx"
    SCANNED_PDF = "scanned_pdf"


class PageData(BaseModel):
    """Extracted text and metadata for a single document page."""

    page_number: int = Field(description="1-indexed page number")
    text: str = Field(description="Extracted clean text content of the page")
    char_count: int = Field(default=0, description="Total characters in this page")
    is_ocr: bool = Field(default=False, description="True if text was extracted via OCR")


class PageSummary(BaseModel):
    """Lightweight page summary for API responses."""

    page_number: int
    char_count: int
    is_ocr: bool


class DocumentResponse(BaseModel):
    """Standard document representation returned by the API."""

    id: str = Field(description="Unique document ID (MongoDB ObjectId string)")
    filename: str = Field(description="Original file name")
    file_type: str = Field(description="Detected file format (pdf, docx)")
    file_size_bytes: int = Field(description="File size in bytes")
    total_pages: int = Field(default=0, description="Total number of parsed pages")
    status: DocumentStatus = Field(description="Processing status")
    error_message: Optional[str] = Field(default=None, description="Error reason if failed")
    created_at: datetime = Field(description="Creation timestamp (UTC)")
    updated_at: datetime = Field(description="Last update timestamp (UTC)")


class DocumentDetailResponse(DocumentResponse):
    """Detailed document representation including page-by-page breakdown."""

    pages: List[PageSummary] = Field(default_factory=list, description="Page-level summaries")


class DocumentListResponse(BaseModel):
    """Paginated or complete list of uploaded documents."""

    total: int = Field(description="Total count of documents")
    documents: List[DocumentResponse] = Field(description="List of document summaries")
