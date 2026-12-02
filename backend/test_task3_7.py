"""Endpoint tests for Phase 3, Task 3.7: POST /api/v1/chat/ask."""

import asyncio
import io
import json
import os
import shutil
import sys
from typing import Any, Dict, Tuple
from unittest.mock import patch

from fastapi import UploadFile
import pymupdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.core.config import get_settings
from app.core.database import db_manager, get_database
from app.main import app
from app.models.chat import QueryResponse
from app.services.document_service import document_service

TEMP_DIR = os.path.join(BASE_DIR, "temp_task3_7_data")


async def _asgi_post_json(path: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Invoke the FastAPI ASGI app directly in-process and return (status_code, json_body)."""
    raw_body = json.dumps(payload).encode("utf-8")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": [
            (b"host", b"testserver"),
            (b"content-type", b"application/json"),
            (b"content-length", str(len(raw_body)).encode("ascii")),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    request_sent = False
    status_code = 500
    response_chunks = []

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": raw_body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
        elif message["type"] == "http.response.body":
            response_chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    body_text = b"".join(response_chunks).decode("utf-8")
    return status_code, json.loads(body_text) if body_text else {}


def _create_test_pdf(file_path: str) -> None:
    doc = pymupdf.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text(
        pymupdf.Point(50, 72),
        "DocuMind AI Overview\n\nThis document describes deployment policies.",
        fontsize=12,
    )
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text(
        pymupdf.Point(50, 72),
        (
            "Access Token Rotation Policy\n\n"
            "Service API signing keys must rotate every 30 days using Ed25519 signatures."
        ),
        fontsize=12,
    )
    doc.save(file_path)
    doc.close()


async def run_endpoint_tests() -> bool:
    print("=======================================================", flush=True)
    print("TASK 3.7: POST /api/v1/chat/ask ENDPOINT TESTS", flush=True)
    print("=======================================================", flush=True)

    settings = get_settings()
    db_manager.connect()
    db = get_database()
    assert db is not None, "MongoDB connection failed."

    # 1. OpenAPI route preservation & new /ask route check
    schema = app.openapi()
    paths = schema["paths"]
    assert "/api/v1/chat/ask" in paths and "post" in paths["/api/v1/chat/ask"]
    assert "/api/v1/chat/query" in paths
    assert "/api/v1/chat/stream" in paths
    assert "/api/v1/chat/history" in paths
    print("1. OpenAPI Route Registration & Existing Routes Preserved: PASSED", flush=True)

    os.makedirs(TEMP_DIR, exist_ok=True)
    pdf_filename = "task37_rotation_policy.pdf"
    pdf_path = os.path.join(TEMP_DIR, pdf_filename)
    _create_test_pdf(pdf_path)

    doc_id = None

    try:
        with open(pdf_path, "rb") as f:
            upload = UploadFile(filename=pdf_filename, file=io.BytesIO(f.read()))
            ingested = await document_service.ingest_document(upload)
        assert ingested.status.value == "completed", f"Ingestion failed: {ingested.error_message}"
        doc_id = ingested.id

        # 2. Request validation errors (422)
        status_blank, _ = await _asgi_post_json(
            "/api/v1/chat/ask",
            {"document_id": doc_id, "question": "   "},
        )
        assert status_blank == 422, f"Expected 422, got {status_blank}"

        status_missing, _ = await _asgi_post_json(
            "/api/v1/chat/ask",
            {"question": "Missing doc id?"},
        )
        assert status_missing == 422, f"Expected 422, got {status_missing}"
        print("2. Request Validation (422 for blank/missing fields): PASSED", flush=True)

        # 3. Malformed document_id (400)
        status_bad_id, bad_body = await _asgi_post_json(
            "/api/v1/chat/ask",
            {"document_id": "invalid-doc-id", "question": "What algorithm is used?"},
        )
        assert status_bad_id == 400, f"Expected 400, got {status_bad_id}"
        print(f"3. Invalid Document ID Format (400): PASSED ({bad_body['detail']})", flush=True)

        # 4. Non-existent valid ObjectId (404)
        status_not_found, nf_body = await _asgi_post_json(
            "/api/v1/chat/ask",
            {
                "document_id": "000000000000000000000000",
                "question": "What algorithm is used?",
            },
        )
        assert status_not_found == 404, f"Expected 404, got {status_not_found}"
        print(f"4. Unknown Document ID (404): PASSED ({nf_body['detail']})", flush=True)

        # 5. Empty retrieval handling (200 with no_sources)
        with patch("app.services.rag_service.rag_service._retrieve_and_hydrate", return_value=[]):
            status_empty, empty_body = await _asgi_post_json(
                "/api/v1/chat/ask",
                {"document_id": doc_id, "question": "Unmatched topic"},
            )
        assert status_empty == 200, f"Expected 200, got {status_empty}"
        assert empty_body["validation_status"] == "no_sources"
        assert empty_body["sources"] == []
        assert empty_body["citations"] == []
        print("5. Empty Retrieval Handling (200 / no_sources): PASSED", flush=True)

        # 6. Upstream generation error handling (503)
        failed_res = QueryResponse(
            query="Test?",
            answer="Unable to generate an answer from the language model at this time. (APIError_503)",
            validation_status="generation_failed",
            sources=[],
        )
        with patch("app.services.rag_service.rag_service.answer_question", return_value=failed_res):
            status_err, _ = await _asgi_post_json(
                "/api/v1/chat/ask",
                {"document_id": doc_id, "question": "Test failure?"},
            )
        assert status_err == 503, f"Expected 503, got {status_err}"
        print("6. Generation Failure Handling (503): PASSED", flush=True)

        # 7. Real End-to-End POST /api/v1/chat/ask (200)
        history_count_before = db["chat_history"].count_documents({})
        status_ok, body = await _asgi_post_json(
            "/api/v1/chat/ask",
            {
                "document_id": doc_id,
                "question": "How often must signing keys rotate and which signature scheme is used?",
                "top_k": 2,
            },
        )
        assert status_ok == 200, f"Expected 200, got {status_ok}: {body}"

        assert body["document_id"] == doc_id
        assert body["validation_status"] == "verified", f"Unexpected status: {body}"
        assert body["model_used"] is not None
        assert "30" in body["answer"] or "Ed25519" in body["answer"]
        assert len(body["sources"]) >= 1
        assert body["sources"][0]["document_id"] == doc_id
        assert body["sources"][0]["page_number"] == 2
        assert len(body["citations"]) >= 1
        assert body["citations"][0]["document_id"] == doc_id
        assert body["citations"][0]["page_number"] == 2
        assert body["citations"][0]["is_verified"] is True

        # Verify no conversation history written by /chat/ask
        history_count_after = db["chat_history"].count_documents({})
        assert history_count_after == history_count_before

        # Verify no secret leakage
        if settings.GEMINI_API_KEY:
            assert settings.GEMINI_API_KEY not in json.dumps(body)

        print("7. Live End-to-End POST /api/v1/chat/ask (200): PASSED", flush=True)
        print(f"   - Model Used : {body['model_used']}", flush=True)
        print(f"   - Answer     : {body['answer']}", flush=True)
        print(f"   - Citations  : {[c['tag'] for c in body['citations']]}", flush=True)
        print(
            f"   - Top Source : chunk={body['sources'][0]['chunk_id']}, "
            f"page={body['sources'][0]['page_number']}, score={body['sources'][0]['score']:.4f}",
            flush=True,
        )

        print("=======================================================", flush=True)
        print("TASK 3.7 ALL ENDPOINT TESTS PASSED", flush=True)
        print("=======================================================", flush=True)
        return True

    finally:
        if doc_id:
            document_service.delete_document(doc_id)
        db_manager.close()
        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    ok = asyncio.run(run_endpoint_tests())
    sys.exit(0 if ok else 1)
