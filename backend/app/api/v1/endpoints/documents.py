"""Document management API endpoints."""

import os
from typing import List, Optional
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.models.chunk import SearchResultChunk
from app.models.document import (
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentResponse,
)
from app.services.document_service import document_service

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}
MAX_FILE_SIZE_MB = 25


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and Parse Document",
)
async def upload_document(file: UploadFile = File(...)) -> DocumentResponse:
    """Upload a PDF or DOCX file to be parsed and stored.

    - Validates file type (.pdf, .docx)
    - Saves document to disk
    - Extracts text page-by-page (PyMuPDF / python-docx with OCR fallback)
    - Records metadata and page contents in MongoDB
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a filename.",
        )

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format '{ext}'. Only .pdf and .docx documents are accepted.",
        )

    try:
        response = await document_service.ingest_document(file)
        return response
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process document: {str(e)}",
        )


@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List All Uploaded Documents",
)
def list_documents() -> DocumentListResponse:
    """Retrieve all uploaded documents ordered by creation time."""
    docs = document_service.list_documents()
    return DocumentListResponse(total=len(docs), documents=docs)


@router.get(
    "/{doc_id}",
    response_model=DocumentDetailResponse,
    summary="Get Document Details and Page Summary",
)
def get_document(doc_id: str) -> DocumentDetailResponse:
    """Retrieve metadata and page-level character counts for a single document."""
    doc = document_service.get_document_detail(doc_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID '{doc_id}' not found.",
        )
    return doc


@router.delete(
    "/{doc_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete Document",
)
def delete_document(doc_id: str) -> dict:
    """Delete a document, its parsed pages, and its physical file on disk."""
    success = document_service.delete_document(doc_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID '{doc_id}' not found.",
        )
    return {"message": "Document deleted successfully", "id": doc_id}


@router.get(
    "/{doc_id}/file",
    summary="Serve Raw Document File",
)
def get_document_file(doc_id: str) -> FileResponse:
    """Serve the raw PDF or DOCX file for in-browser PDF preview or download."""
    file_path = document_service.get_document_file_path(doc_id)
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Raw document file for ID '{doc_id}' not found on server.",
        )

    filename = os.path.basename(file_path).split("_", 1)[-1]
    ext = os.path.splitext(file_path)[1].lower()
    media_type = "application/pdf" if ext == ".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=filename,
    )


class SearchQueryRequest(BaseModel):
    query: str
    top_k: int = 5
    document_ids: Optional[List[str]] = None


@router.post(
    "/search",
    response_model=List[SearchResultChunk],
    summary="Semantic Vector Search Across Documents",
)
def search_documents(request: SearchQueryRequest) -> List[SearchResultChunk]:
    """Retrieve top-k relevant text passages with cosine similarity scores and citations."""
    return document_service.search_chunks(
        query=request.query,
        top_k=request.top_k,
        document_ids=request.document_ids,
    )
