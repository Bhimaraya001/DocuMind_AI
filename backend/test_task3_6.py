"""End-to-end integration test for Phase 3, Task 3.6: Complete RAG Orchestration Pipeline.

Verifies all 7 connected stages:
1. User question
2. Query embedding
3. FAISS semantic retrieval
4. MongoDB chunk hydration
5. RAG context construction
6. Gemini answer generation
7. Citation validation
"""

import asyncio
import io
import os
import shutil
import sys

import pymupdf
from fastapi import UploadFile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.core.config import get_settings
from app.core.database import db_manager, get_database
from app.services.document_service import document_service
from app.services.rag_service import rag_service

TEMP_DIR = os.path.join(BASE_DIR, "temp_task3_6_data")


def _create_sample_pdf(file_path: str) -> None:
    """Create a minimal 2-page PDF document with distinct page facts."""
    doc = pymupdf.open()

    p1 = doc.new_page(width=595, height=842)
    p1.insert_text(
        pymupdf.Point(50, 72),
        (
            "DocuMind AI Product Overview\n\n"
            "DocuMind AI helps teams analyze uploaded PDF and DOCX documents "
            "using local embeddings and structured question answering."
        ),
        fontsize=12,
    )

    p2 = doc.new_page(width=595, height=842)
    p2.insert_text(
        pymupdf.Point(50, 72),
        (
            "Security and Backup Policy\n\n"
            "All archived document backups are encrypted with ChaCha20-Poly1305 "
            "and retained for exactly 180 days before automated purging."
        ),
        fontsize=12,
    )

    doc.save(file_path)
    doc.close()


def test_end_to_end_rag_orchestration() -> bool:
    print("=======================================================", flush=True)
    print("TASK 3.6: END-TO-END RAG ORCHESTRATION TEST", flush=True)
    print("=======================================================", flush=True)

    settings = get_settings()
    db_manager.connect()
    db = get_database()
    assert db is not None, "MongoDB connection failed."

    os.makedirs(TEMP_DIR, exist_ok=True)
    pdf_filename = "task36_backup_policy.pdf"
    pdf_path = os.path.join(TEMP_DIR, pdf_filename)
    _create_sample_pdf(pdf_path)

    doc_id = None
    session_id = "task36_e2e_test_session"

    try:
        with open(pdf_path, "rb") as f:
            upload = UploadFile(filename=pdf_filename, file=io.BytesIO(f.read()))
            ingested = asyncio.run(document_service.ingest_document(upload))

        assert ingested.status.value == "completed", f"Ingestion failed: {ingested.error_message}"
        doc_id = ingested.id
        print(f"1. Document Ingested: '{pdf_filename}' (ID: {doc_id}, Pages: {ingested.total_pages})", flush=True)

        question = "What cipher encrypts archived document backups and how many days are they retained?"
        print(f"2. Submitting Question: '{question}'", flush=True)

        response = rag_service.answer_question(
            question=question,
            top_k=2,
            document_ids=[doc_id],
            session_id=session_id,
        )

        # Verify retrieved & hydrated source
        assert len(response.sources) > 0, "Expected retrieved sources from FAISS + MongoDB hydration"
        top_source = response.sources[0]
        assert top_source.document_id == doc_id
        assert top_source.filename == pdf_filename
        assert top_source.page_number == 2, f"Expected page 2, got page {top_source.page_number}"
        assert "ChaCha20-Poly1305" in top_source.text

        # Verify Gemini answer generation
        assert response.validation_status != "generation_failed", f"Generation failed: {response.answer}"
        assert response.model_used is not None
        assert "ChaCha20" in response.answer or "180" in response.answer, (
            f"Answer did not contain expected grounded fact: {response.answer}"
        )

        # Verify citation validation
        assert response.validation_status == "verified", (
            f"Expected validation_status='verified', got '{response.validation_status}' "
            f"(rejected={response.rejected_citations})"
        )
        assert len(response.citations) >= 1
        assert response.citations[0].document_id == doc_id
        assert response.citations[0].page_number == 2
        assert response.citations[0].is_verified is True
        assert len(response.rejected_citations) == 0

        # Verify no API key leakage
        if settings.GEMINI_API_KEY:
            assert settings.GEMINI_API_KEY not in response.model_dump_json()

        print(f"3. Retrieved Source  : {top_source.citation_tag} (score={top_source.score:.4f}, chunk={top_source.chunk_id})", flush=True)
        print(f"4. Model Used        : {response.model_used}", flush=True)
        print(f"5. Generated Answer  : {response.answer}", flush=True)
        print(f"6. Validation Status : {response.validation_status} (verified={len(response.citations)}, rejected={len(response.rejected_citations)})", flush=True)
        print(f"7. Verified Citation : {[ (c.document_id, c.filename, c.page_number, c.is_verified) for c in response.citations ]}", flush=True)
        print("=======================================================", flush=True)
        print("TASK 3.6 END-TO-END TEST PASSED", flush=True)
        print("=======================================================", flush=True)
        return True

    finally:
        if doc_id:
            document_service.delete_document(doc_id)
        db["chat_history"].delete_many({"session_id": session_id})
        db_manager.close()
        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    ok = test_end_to_end_rag_orchestration()
    sys.exit(0 if ok else 1)
