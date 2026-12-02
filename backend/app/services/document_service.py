"""Document ingestion, parsing orchestration, and MongoDB persistence service."""

from datetime import datetime, timezone
import logging
import os
import shutil
from typing import List, Optional
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import UploadFile

from app.core.database import get_database
from app.models.chunk import DocumentChunk, SearchResultChunk
from app.models.document import (
    DocumentDetailResponse,
    DocumentResponse,
    DocumentStatus,
    FileType,
    PageData,
    PageSummary,
)
from app.services.chunking import page_chunker
from app.services.embedding import embedding_service
from app.services.parsers.docx_parser import docx_parser
from app.services.parsers.pdf_parser import pdf_parser
from app.services.vector_store import vector_store

logger = logging.getLogger("documind.document_service")


class DocumentService:
    """Orchestrates document saving, parsing, and database persistence."""

    UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "uploads"))

    def __init__(self) -> None:
        os.makedirs(self.UPLOAD_DIR, exist_ok=True)

    def _get_collection(self, name: str):
        db = get_database()
        if db is None:
            raise RuntimeError("Database connection is not available. Please check MongoDB status.")
        return db[name]

    def _detect_file_type(self, filename: str) -> FileType:
        ext = os.path.splitext(filename)[1].lower()
        if ext == ".pdf":
            return FileType.PDF
        elif ext in [".docx", ".doc"]:
            return FileType.DOCX
        else:
            raise ValueError(f"Unsupported file format: '{ext}'. Allowed formats: .pdf, .docx")

    async def ingest_document(self, upload_file: UploadFile) -> DocumentResponse:
        """Save raw upload, parse pages with metadata, and persist to MongoDB.

        Args:
            upload_file: FastAPI UploadFile object.

        Returns:
            DocumentResponse with status COMPLETED or FAILED.
        """
        filename = upload_file.filename or "unnamed_document"
        file_type = self._detect_file_type(filename)
        doc_id = ObjectId()
        doc_id_str = str(doc_id)

        # Build unique file destination
        safe_filename = f"{doc_id_str}_{os.path.basename(filename)}"
        target_path = os.path.join(self.UPLOAD_DIR, safe_filename)

        # Write uploaded file to disk
        try:
            with open(target_path, "wb") as buffer:
                shutil.copyfileobj(upload_file.file, buffer)
            file_size = os.path.getsize(target_path)
        except Exception as e:
            logger.error(f"Failed to write uploaded file to disk: {str(e)}")
            raise IOError(f"Could not save file: {str(e)}")

        now = datetime.now(timezone.utc)
        docs_col = self._get_collection("documents")
        pages_col = self._get_collection("document_pages")

        # Initial Document Record
        doc_record = {
            "_id": doc_id,
            "filename": filename,
            "file_type": file_type.value,
            "file_size_bytes": file_size,
            "file_path": target_path,
            "total_pages": 0,
            "status": DocumentStatus.PROCESSING.value,
            "error_message": None,
            "created_at": now,
            "updated_at": now,
        }
        docs_col.insert_one(doc_record)

        # Parse document pages
        try:
            if file_type == FileType.PDF:
                pages: List[PageData] = pdf_parser.parse(target_path)
            elif file_type == FileType.DOCX:
                pages = docx_parser.parse(target_path)
            else:
                raise ValueError(f"No parser available for type: {file_type}")

            # Store page records in document_pages collection
            if pages:
                page_records = [
                    {
                        "document_id": doc_id,
                        "page_number": p.page_number,
                        "text": p.text,
                        "char_count": p.char_count,
                        "is_ocr": p.is_ocr,
                        "created_at": now,
                    }
                    for p in pages
                ]
                pages_col.insert_many(page_records)

            total_pages = len(pages)

            # Generate semantic chunks preserving page boundaries
            chunks: List[DocumentChunk] = page_chunker.chunk_pages(doc_id_str, filename, pages)
            if chunks:
                chunks_col = self._get_collection("document_chunks")
                chunks_col.insert_many([c.model_dump() for c in chunks])

                # Vectorize chunks and index in FAISS vector store
                chunk_texts = [c.text for c in chunks]
                embeddings = embedding_service.embed_texts(chunk_texts)
                vector_store.add_chunks(chunks, embeddings)

            updated_now = datetime.now(timezone.utc)

            docs_col.update_one(
                {"_id": doc_id},
                {
                    "$set": {
                        "total_pages": total_pages,
                        "status": DocumentStatus.COMPLETED.value,
                        "updated_at": updated_now,
                    }
                },
            )

            logger.info(
                f"Successfully parsed and stored document '{filename}' (ID: {doc_id_str}, Pages: {total_pages})"
            )

            return DocumentResponse(
                id=doc_id_str,
                filename=filename,
                file_type=file_type.value,
                file_size_bytes=file_size,
                total_pages=total_pages,
                status=DocumentStatus.COMPLETED,
                error_message=None,
                created_at=now,
                updated_at=updated_now,
            )

        except Exception as e:
            logger.error(f"Failed during parsing for '{filename}': {str(e)}")
            failed_now = datetime.now(timezone.utc)
            docs_col.update_one(
                {"_id": doc_id},
                {
                    "$set": {
                        "status": DocumentStatus.FAILED.value,
                        "error_message": str(e),
                        "updated_at": failed_now,
                    }
                },
            )
            return DocumentResponse(
                id=doc_id_str,
                filename=filename,
                file_type=file_type.value,
                file_size_bytes=file_size,
                total_pages=0,
                status=DocumentStatus.FAILED,
                error_message=str(e),
                created_at=now,
                updated_at=failed_now,
            )

    def list_documents(self) -> List[DocumentResponse]:
        """List all documents ordered by creation date descending."""
        docs_col = self._get_collection("documents")
        records = docs_col.find().sort("created_at", -1)

        result: List[DocumentResponse] = []
        for doc in records:
            result.append(
                DocumentResponse(
                    id=str(doc["_id"]),
                    filename=doc["filename"],
                    file_type=doc["file_type"],
                    file_size_bytes=doc.get("file_size_bytes", 0),
                    total_pages=doc.get("total_pages", 0),
                    status=DocumentStatus(doc["status"]),
                    error_message=doc.get("error_message"),
                    created_at=doc["created_at"],
                    updated_at=doc["updated_at"],
                )
            )
        return result

    def get_document_detail(self, doc_id_str: str) -> Optional[DocumentDetailResponse]:
        """Fetch document details including page summaries."""
        try:
            doc_id = ObjectId(doc_id_str)
        except InvalidId:
            return None

        docs_col = self._get_collection("documents")
        pages_col = self._get_collection("document_pages")

        doc = docs_col.find_one({"_id": doc_id})
        if not doc:
            return None

        pages_cursor = pages_col.find({"document_id": doc_id}).sort("page_number", 1)
        pages_summary = [
            PageSummary(
                page_number=p["page_number"],
                char_count=p.get("char_count", 0),
                is_ocr=p.get("is_ocr", False),
            )
            for p in pages_cursor
        ]

        return DocumentDetailResponse(
            id=str(doc["_id"]),
            filename=doc["filename"],
            file_type=doc["file_type"],
            file_size_bytes=doc.get("file_size_bytes", 0),
            total_pages=doc.get("total_pages", 0),
            status=DocumentStatus(doc["status"]),
            error_message=doc.get("error_message"),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
            pages=pages_summary,
        )

    def get_document_pages(self, doc_id_str: str) -> List[PageData]:
        """Fetch all raw page texts for a document (used in Phase 2 chunking)."""
        try:
            doc_id = ObjectId(doc_id_str)
        except InvalidId:
            return []

        pages_col = self._get_collection("document_pages")
        cursor = pages_col.find({"document_id": doc_id}).sort("page_number", 1)

        return [
            PageData(
                page_number=p["page_number"],
                text=p["text"],
                char_count=p.get("char_count", len(p["text"])),
                is_ocr=p.get("is_ocr", False),
            )
            for p in cursor
        ]

    def get_document_file_path(self, doc_id_str: str) -> Optional[str]:
        """Get the absolute disk path to the document file."""
        try:
            doc_id = ObjectId(doc_id_str)
        except InvalidId:
            return None

        docs_col = self._get_collection("documents")
        doc = docs_col.find_one({"_id": doc_id})
        if not doc or not os.path.exists(doc.get("file_path", "")):
            return None

        return doc["file_path"]

    def delete_document(self, doc_id_str: str) -> bool:
        """Delete document record, its parsed pages, and the physical file on disk."""
        try:
            doc_id = ObjectId(doc_id_str)
        except InvalidId:
            return False

        docs_col = self._get_collection("documents")
        pages_col = self._get_collection("document_pages")

        doc = docs_col.find_one({"_id": doc_id})
        if not doc:
            return False

        # Remove physical file
        file_path = doc.get("file_path")
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError as e:
                logger.warning(f"Failed to delete disk file '{file_path}': {str(e)}")

        # Delete database records
        chunks_col = self._get_collection("document_chunks")
        chunks_col.delete_many({"document_id": doc_id_str})
        pages_col.delete_many({"document_id": doc_id})
        docs_col.delete_one({"_id": doc_id})

        # Remove vectors from FAISS index
        vector_store.delete_document_vectors(doc_id_str)

        logger.info(f"Deleted document '{doc.get('filename')}' (ID: {doc_id_str})")
        return True

    def search_chunks(
        self,
        query: str,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
    ) -> List[SearchResultChunk]:
        """Perform semantic similarity search on stored document chunks."""
        query_vector = embedding_service.embed_query(query)
        return vector_store.search(
            query_embedding=query_vector,
            top_k=top_k,
            document_ids=document_ids,
        )


document_service = DocumentService()
