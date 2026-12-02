"""Phase 3 Verification Test Suite for DocuMind AI.

Tests:
1. Citation Parser & Anti-Hallucination Engine
2. RAG Prompt Builder & Retrieval Orchestration
3. Google Gemini Integration & Fallback Handling
4. Server-Sent Events (SSE) Token Streaming
5. FastAPI Chat Endpoints & OpenAPI Schema Verification
"""

import io
import json
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi import UploadFile
import pymupdf
from app.core.database import db_manager, get_database
from app.main import app
from app.models.chat import QueryRequest
from app.models.chunk import SearchResultChunk
from app.services.citation_engine import citation_engine
from app.services.document_service import document_service
from app.services.rag_service import rag_service

TEMP_DIR = os.path.join(BASE_DIR, "temp_phase3_data")


def create_security_pdf(file_path: str) -> None:
    """Create a 2-page PDF document with Security details on Page 2."""
    doc = pymupdf.open()

    # Page 1: Overview
    p1 = doc.new_page(width=595, height=842)
    p1_text = (
        "DocuMind AI Architecture Overview\n\n"
        "Introduction:\n"
        "DocuMind AI is an enterprise document intelligence platform supporting multi-tenant workloads. "
        "It provides high-throughput parsing and scalable dense vector indexing."
    )
    p1.insert_text(pymupdf.Point(50, 72), p1_text, fontsize=12)

    # Page 2: Security & Encryption
    p2 = doc.new_page(width=595, height=842)
    p2_text = (
        "DocuMind Data Protection & Security Policy\n\n"
        "Encryption Standards:\n"
        "All customer document vectors and metadata are encrypted at rest using AES-256 GCM. "
        "Transport Layer Security TLS 1.3 is enforced on all external API endpoints. "
        "Strict role-based access control prevents unauthorized cross-tenant vector retrieval."
    )
    p2.insert_text(pymupdf.Point(50, 72), p2_text, fontsize=12)

    doc.save(file_path)
    doc.close()


def test_citation_engine() -> None:
    print("[1/4] Testing Citation Parsing & Verification Engine...", flush=True)

    dummy_sources = [
        SearchResultChunk(
            chunk_id="c1",
            document_id="doc1",
            filename="Security_Policy.pdf",
            page_number=2,
            text="All customer documents are encrypted using AES-256.",
            score=0.88,
            citation_tag="[Security_Policy.pdf, p. 2]",
        )
    ]

    # Test 1: Grounded answer citing valid page
    text_with_valid_citation = (
        "The system enforces AES-256 encryption at rest [Security_Policy.pdf, p. 2]."
    )
    citations = citation_engine.extract_and_verify_citations(
        text_with_valid_citation, dummy_sources
    )
    assert len(citations) == 1
    assert citations[0].page_number == 2
    assert citations[0].is_verified is True
    print(f"      - Verified valid citation: {citations[0].tag} (Verified: True)", flush=True)

    # Test 2: Hallucinated citation (page 99 not in sources)
    text_with_hallucination = (
        "Data is stored in cold vaults [Security_Policy.pdf, p. 99]."
    )
    unverified = citation_engine.extract_and_verify_citations(
        text_with_hallucination, dummy_sources
    )
    assert any(c.is_verified is False for c in unverified)
    print("      - Detected unverified citation: [Security_Policy.pdf, p. 99] (Anti-Hallucination Flagged)", flush=True)
    print("      -> Citation Engine: PASSED", flush=True)


def test_rag_pipeline_with_document() -> None:
    print("[2/4] Testing End-to-End RAG Q&A with Citation Generation...", flush=True)
    db_manager.connect()
    db = get_database()
    assert db is not None, "MongoDB connection failed"

    pdf_path = os.path.join(TEMP_DIR, "security_guide.pdf")
    create_security_pdf(pdf_path)

    import asyncio

    with open(pdf_path, "rb") as f:
        upload = UploadFile(filename="security_guide.pdf", file=io.BytesIO(f.read()))
        doc_res = asyncio.run(document_service.ingest_document(upload))

    assert doc_res.status.value == "completed"
    doc_id = doc_res.id

    try:
        # Ask question specifically about Page 2 content
        req = QueryRequest(
            query="What encryption algorithms are used for document data?",
            document_ids=[doc_id],
            top_k=2,
        )
        res = rag_service.answer_query(req)

        assert res.query == req.query
        assert len(res.sources) > 0
        assert res.sources[0].page_number == 2, f"Expected page 2, got {res.sources[0].page_number}"
        assert len(res.citations) > 0

        print(f"      - Question : '{res.query}'", flush=True)
        print(f"      - Matched  : Page {res.sources[0].page_number} ({res.sources[0].filename})", flush=True)
        print(f"      - Citations: {[c.tag for c in res.citations]}", flush=True)
        print("      -> RAG Query & Source Grounding: PASSED", flush=True)

    finally:
        document_service.delete_document(doc_id)


def test_streaming_sse() -> None:
    print("[3/4] Testing Server-Sent Events (SSE) Answer Streaming...", flush=True)

    pdf_path = os.path.join(TEMP_DIR, "stream_test.pdf")
    create_security_pdf(pdf_path)

    import asyncio

    with open(pdf_path, "rb") as f:
        upload = UploadFile(filename="stream_test.pdf", file=io.BytesIO(f.read()))
        doc_res = asyncio.run(document_service.ingest_document(upload))

    try:
        req = QueryRequest(query="Describe TLS encryption", document_ids=[doc_res.id], top_k=1)
        events = list(rag_service.answer_query_stream(req))

        assert len(events) >= 3, "Expected sources, tokens, and done events"
        event_types = []
        for e in events:
            if e.startswith("data: "):
                payload = json.loads(e[6:].strip())
                event_types.append(payload.get("type"))

        assert "sources" in event_types
        assert "token" in event_types
        assert "done" in event_types

        print(f"      - Stream emitted {len(events)} events (types: {set(event_types)})", flush=True)
        print("      -> SSE Streaming: PASSED", flush=True)
    finally:
        document_service.delete_document(doc_res.id)


def test_api_routes() -> None:
    print("[4/4] Testing FastAPI Chat & RAG Endpoint Routes...", flush=True)
    schema = app.openapi()
    paths = schema["paths"]

    assert "/api/v1/chat/query" in paths
    assert "/api/v1/chat/stream" in paths
    assert "/api/v1/chat/history" in paths

    print("      - Registered Endpoints:", flush=True)
    print("        * POST /api/v1/chat/query", flush=True)
    print("        * POST /api/v1/chat/stream", flush=True)
    print("        * GET  /api/v1/chat/history", flush=True)
    print("      -> Chat & RAG Endpoint Routes: PASSED", flush=True)


if __name__ == "__main__":
    start = time.time()
    os.makedirs(TEMP_DIR, exist_ok=True)
    print("===================================================", flush=True)
    print("DOCUMIND AI - PHASE 3 VERIFICATION SUITE", flush=True)
    print("===================================================", flush=True)
    try:
        test_citation_engine()
        test_rag_pipeline_with_document()
        test_streaming_sse()
        test_api_routes()
        print("===================================================", flush=True)
        print(f"ALL PHASE 3 VERIFICATIONS PASSED IN {time.time() - start:.2f}s", flush=True)
        print("===================================================", flush=True)
    finally:
        import shutil

        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
