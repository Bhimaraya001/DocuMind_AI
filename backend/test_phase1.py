"""Phase 1 Automated Test Suite for DocuMind AI.

Tests:
1. Dynamic PDF Generation & PyMuPDF Parsing (Page-level text extraction)
2. Dynamic DOCX Generation & python-docx Parsing (Paragraphs, tables, pages)
3. Document Service Ingestion, MongoDB persistence, and cleanup
4. FastAPI OpenAPI schema compilation with /api/v1/documents endpoints
"""

import io
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import docx
from fastapi import UploadFile
import pymupdf
from app.core.database import db_manager, get_database
from app.main import app
from app.models.document import DocumentStatus, FileType
from app.services.document_service import document_service
from app.services.parsers.docx_parser import docx_parser
from app.services.parsers.pdf_parser import pdf_parser

TEMP_DIR = os.path.join(BASE_DIR, "temp_test_data")


def create_sample_pdf(file_path: str) -> None:
    """Create a sample 2-page PDF file with known content."""
    doc = pymupdf.open()

    # Page 1
    page1 = doc.new_page(width=595, height=842)
    p1_text = (
        "DocuMind AI Architecture - Page 1\n\n"
        "Chapter 1: Intelligent Ingestion Pipeline\n"
        "DocuMind AI extracts structured text from heterogeneous file types "
        "including digital PDFs, scanned documents, and Word DOCX files."
    )
    page1.insert_text(pymupdf.Point(50, 72), p1_text, fontsize=12)

    # Page 2
    page2 = doc.new_page(width=595, height=842)
    p2_text = (
        "DocuMind AI Architecture - Page 2\n\n"
        "Chapter 2: Deterministic Page Citations\n"
        "Every extracted passage is strictly tagged with its origin page number "
        "allowing users to verify the exact source of AI answers."
    )
    page2.insert_text(pymupdf.Point(50, 72), p2_text, fontsize=12)

    doc.save(file_path)
    doc.close()


def create_sample_docx(file_path: str) -> None:
    """Create a sample DOCX file with headings, paragraphs, and a table."""
    doc = docx.Document()
    doc.add_heading("DocuMind AI - DOCX Extraction Test", level=1)
    doc.add_paragraph("This is the first section of the test document for DOCX parsing.")

    # Add a table
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Target"
    table.cell(1, 0).text = "Citation Precision"
    table.cell(1, 1).text = "100%"

    doc.add_page_break()
    doc.add_heading("Section 2: Synthetic Page After Break", level=2)
    doc.add_paragraph("Content following an explicit page break in Microsoft Word.")

    doc.save(file_path)


def test_pdf_parser() -> None:
    print("[1/4] Testing PyMuPDF PDF Parser...", flush=True)
    pdf_path = os.path.join(TEMP_DIR, "sample_test.pdf")
    create_sample_pdf(pdf_path)

    pages = pdf_parser.parse(pdf_path)
    assert len(pages) == 2, f"Expected 2 pages, got {len(pages)}"
    assert pages[0].page_number == 1, "Page 1 number mismatch"
    assert "Chapter 1: Intelligent Ingestion Pipeline" in pages[0].text
    assert pages[1].page_number == 2, "Page 2 number mismatch"
    assert "Chapter 2: Deterministic Page Citations" in pages[1].text
    print(f"      - Page 1 extracted ({pages[0].char_count} chars): verified content", flush=True)
    print(f"      - Page 2 extracted ({pages[1].char_count} chars): verified content", flush=True)
    print("      -> PDF Parser: PASSED", flush=True)


def test_docx_parser() -> None:
    print("[2/4] Testing python-docx DOCX Parser...", flush=True)
    docx_path = os.path.join(TEMP_DIR, "sample_test.docx")
    create_sample_docx(docx_path)

    pages = docx_parser.parse(docx_path)
    assert len(pages) >= 2, f"Expected at least 2 pages across break, got {len(pages)}"
    assert "DOCX Extraction Test" in pages[0].text
    assert "Citation Precision" in pages[0].text
    assert "Section 2: Synthetic Page After Break" in pages[1].text
    print(f"      - Extracted {len(pages)} page(s) preserving table & page break", flush=True)
    print("      -> DOCX Parser: PASSED", flush=True)


def test_document_service_and_mongodb() -> None:
    print("[3/4] Testing Document Ingestion Service & MongoDB Storage...", flush=True)
    db_manager.connect()
    db = get_database()
    assert db is not None, "MongoDB connection failed"

    # Ingest PDF
    pdf_path = os.path.join(TEMP_DIR, "sample_test.pdf")
    with open(pdf_path, "rb") as f:
        pdf_file = UploadFile(filename="sample_test.pdf", file=io.BytesIO(f.read()))

    import asyncio

    pdf_res = asyncio.run(document_service.ingest_document(pdf_file))
    assert pdf_res.status == DocumentStatus.COMPLETED
    assert pdf_res.total_pages == 2
    assert pdf_res.file_type == FileType.PDF.value
    print(f"      - Ingested PDF '{pdf_res.filename}' (ID: {pdf_res.id}, Status: {pdf_res.status})", flush=True)

    # Ingest DOCX
    docx_path = os.path.join(TEMP_DIR, "sample_test.docx")
    with open(docx_path, "rb") as f:
        docx_file = UploadFile(filename="sample_test.docx", file=io.BytesIO(f.read()))

    docx_res = asyncio.run(document_service.ingest_document(docx_file))
    assert docx_res.status == DocumentStatus.COMPLETED
    assert docx_res.total_pages >= 2
    print(f"      - Ingested DOCX '{docx_res.filename}' (ID: {docx_res.id}, Status: {docx_res.status})", flush=True)

    # Verify listing
    all_docs = document_service.list_documents()
    assert any(d.id == pdf_res.id for d in all_docs), "PDF document missing from list"
    assert any(d.id == docx_res.id for d in all_docs), "DOCX document missing from list"
    print(f"      - Listed {len(all_docs)} total document(s) in database", flush=True)

    # Verify detail and page data
    detail = document_service.get_document_detail(pdf_res.id)
    assert detail is not None
    assert len(detail.pages) == 2
    raw_pages = document_service.get_document_pages(pdf_res.id)
    assert len(raw_pages) == 2
    print(f"      - Verified detail and raw pages for ID {pdf_res.id}", flush=True)

    # Test file path retrieval
    file_disk_path = document_service.get_document_file_path(pdf_res.id)
    assert file_disk_path is not None and os.path.exists(file_disk_path)
    print("      - Verified disk file existence for preview serving", flush=True)

    # Test deletion and cleanup
    del_pdf = document_service.delete_document(pdf_res.id)
    del_docx = document_service.delete_document(docx_res.id)
    assert del_pdf and del_docx
    assert document_service.get_document_detail(pdf_res.id) is None
    assert not os.path.exists(file_disk_path)
    print("      - Deleted documents, cleaned database pages and purged disk files", flush=True)
    print("      -> Document Service & MongoDB Ingestion: PASSED", flush=True)


def test_api_routes() -> None:
    print("[4/4] Testing FastAPI Endpoints Registration...", flush=True)
    schema = app.openapi()
    paths = schema["paths"]

    assert "/api/v1/documents/upload" in paths
    assert "/api/v1/documents" in paths
    assert "/api/v1/documents/{doc_id}" in paths
    assert "/api/v1/documents/{doc_id}/file" in paths

    print("      - Registered Endpoints:", flush=True)
    print("        * POST   /api/v1/documents/upload", flush=True)
    print("        * GET    /api/v1/documents", flush=True)
    print("        * GET    /api/v1/documents/{doc_id}", flush=True)
    print("        * DELETE /api/v1/documents/{doc_id}", flush=True)
    print("        * GET    /api/v1/documents/{doc_id}/file", flush=True)
    print("      -> OpenAPI Endpoint Routes: PASSED", flush=True)


if __name__ == "__main__":
    start_time = time.time()
    os.makedirs(TEMP_DIR, exist_ok=True)
    print("===================================================", flush=True)
    print("DOCUMIND AI - PHASE 1 VERIFICATION SUITE", flush=True)
    print("===================================================", flush=True)
    try:
        test_pdf_parser()
        test_docx_parser()
        test_document_service_and_mongodb()
        test_api_routes()
        print("===================================================", flush=True)
        print(f"ALL PHASE 1 VERIFICATIONS PASSED IN {time.time() - start_time:.2f}s", flush=True)
        print("===================================================", flush=True)
    finally:
        # Clean up temporary test data directory
        import shutil

        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
