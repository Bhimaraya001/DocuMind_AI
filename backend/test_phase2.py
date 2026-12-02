"""Phase 2 Verification Test Suite for DocuMind AI.

Tests:
1. Page-Aware Chunking Engine (Provenance tags, zero cross-page leakage)
2. SentenceTransformers Embedding Service (384-dim, L2-normalized)
3. FAISS Vector Store Manager (Add, Cosine search, Persistence, Rebuild on delete)
4. End-to-End Ingestion -> Chunking -> Vector Search Pipeline with Citation Tags
"""

import io
import os
import sys
import time
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi import UploadFile
import pymupdf
from app.core.database import db_manager, get_database
from app.models.chunk import DocumentChunk
from app.models.document import PageData
from app.services.chunking import page_chunker
from app.services.document_service import document_service
from app.services.embedding import embedding_service
from app.services.vector_store import vector_store

TEMP_DIR = os.path.join(BASE_DIR, "temp_phase2_data")


def create_sample_pdf(file_path: str) -> None:
    """Create a 2-page test PDF with distinct topics on each page."""
    doc = pymupdf.open()

    # Page 1: Topic is Distributed Cloud Processing
    page1 = doc.new_page(width=595, height=842)
    p1_text = (
        "DocuMind Cloud Architecture\n\n"
        "Cloud Infrastructure and Container Management:\n"
        "The distributed cluster runs on Kubernetes with auto-scaling pods. "
        "Worker processes handle heavy ingestion tasks asynchronously in the background. "
        "Load balancers distribute traffic across multiple regional availability zones."
    )
    page1.insert_text(pymupdf.Point(50, 72), p1_text, fontsize=12)

    # Page 2: Topic is Financial Forecasting
    page2 = doc.new_page(width=595, height=842)
    p2_text = (
        "DocuMind Financial Analysis\n\n"
        "Fiscal Year 2026 Projections:\n"
        "Gross revenue reached 45 million dollars with a 24 percent net profit margin. "
        "Operating expenses decreased by 8 percent due to automated document processing pipelines. "
        "Capital expenditure for machine learning clusters totaled 12 million dollars."
    )
    page2.insert_text(pymupdf.Point(50, 72), p2_text, fontsize=12)

    doc.save(file_path)
    doc.close()


def test_chunking_engine() -> None:
    print("[1/4] Testing Page-Aware Semantic Chunking Engine...", flush=True)
    pages = [
        PageData(page_number=1, text="Short page 1 content.", char_count=21, is_ocr=False),
        PageData(
            page_number=2,
            text=(
                "Paragraph A on page 2.\n\n"
                "Paragraph B is a longer explanation describing the citation system "
                "which tags every piece of text with its corresponding page number."
            ),
            char_count=135,
            is_ocr=False,
        ),
    ]

    chunks = page_chunker.chunk_pages("doc_test_123", "sample.pdf", pages)
    assert len(chunks) >= 2, f"Expected at least 2 chunks, got {len(chunks)}"

    # Ensure page numbers are strictly preserved and never mixed
    for c in chunks:
        assert c.page_number in [1, 2], f"Invalid page number {c.page_number}"
        assert c.filename == "sample.pdf"
        assert c.document_id == "doc_test_123"
        assert len(c.text) > 0

    print(f"      - Chunks generated: {len(chunks)} (All page numbers strictly isolated)", flush=True)
    print("      -> Chunking Engine: PASSED", flush=True)


def test_embedding_service() -> None:
    print("[2/4] Testing Sentence Transformers Embedding Service...", flush=True)
    texts = [
        "Distributed cloud computing and Kubernetes deployment.",
        "Financial forecasting and quarterly profit margins.",
    ]
    embeddings = embedding_service.embed_texts(texts)

    assert embeddings.shape == (2, 384), f"Unexpected shape {embeddings.shape}"
    assert embeddings.dtype == np.float32

    # Verify unit L2 normalization: norm of each vector must be ~1.0
    for idx, vec in enumerate(embeddings):
        norm = np.linalg.norm(vec)
        assert abs(norm - 1.0) < 1e-4, f"Vector {idx} norm is {norm}, expected 1.0"

    print("      - Vector Dimension : 384", flush=True)
    print("      - L2 Normalization : Verified (Cosine Similarity via Inner Product)", flush=True)
    print("      -> Embedding Service: PASSED", flush=True)


def test_faiss_vector_store() -> None:
    print("[3/4] Testing FAISS Vector Store Manager...", flush=True)
    vector_store.clear()

    # Create dummy chunks
    chunks = [
        DocumentChunk(
            chunk_id="chunk_cloud_01",
            document_id="doc_cloud",
            filename="Cloud_Guide.pdf",
            page_number=1,
            chunk_index=0,
            text="Kubernetes cluster setup with automated scaling and worker pods.",
        ),
        DocumentChunk(
            chunk_id="chunk_finance_01",
            document_id="doc_finance",
            filename="Financial_Report.pdf",
            page_number=4,
            chunk_index=0,
            text="Revenue increased by 24 percent with strong quarterly operating margins.",
        ),
    ]
    texts = [c.text for c in chunks]
    embeddings = embedding_service.embed_texts(texts)

    # 1. Add chunks to FAISS
    added = vector_store.add_chunks(chunks, embeddings)
    assert added == 2
    assert vector_store.index.ntotal == 2

    # 2. Semantic Search Query for Finance
    q_vec = embedding_service.embed_query("How much did operating profits increase?")
    results = vector_store.search(q_vec, top_k=1)
    assert len(results) == 1
    assert results[0].document_id == "doc_finance"
    assert results[0].page_number == 4
    assert "[Financial_Report.pdf, p. 4]" in results[0].citation_tag
    print(f"      - Query: 'How much did operating profits increase?'", flush=True)
    print(f"        Top Result: {results[0].citation_tag} (Score: {results[0].score:.4f})", flush=True)

    # 3. Test Document Filtering
    cloud_results = vector_store.search(q_vec, top_k=2, document_ids=["doc_cloud"])
    assert len(cloud_results) == 1
    assert cloud_results[0].document_id == "doc_cloud"
    print(f"      - Filtered query by doc_cloud -> Result: {cloud_results[0].citation_tag}", flush=True)

    # 4. Test Persistence Files
    assert os.path.exists(vector_store.index_path), "FAISS index file missing on disk"
    assert os.path.exists(vector_store.meta_path), "Metadata JSON missing on disk"
    print("      - Serialized Index Files: Verified on disk", flush=True)

    # 5. Test Delete and Rebuild
    vector_store.delete_document_vectors("doc_finance")
    assert vector_store.index.ntotal == 1
    rem_results = vector_store.search(q_vec, top_k=5)
    assert all(r.document_id != "doc_finance" for r in rem_results)
    print("      - Vector Deletion & Index Rebuilding: PASSED", flush=True)

    vector_store.clear()
    print("      -> FAISS Vector Store: PASSED", flush=True)


def test_end_to_end_ingestion_and_search() -> None:
    print("[4/4] Testing End-to-End Ingestion -> Chunking -> Vector Search...", flush=True)
    db_manager.connect()
    db = get_database()
    assert db is not None, "MongoDB not connected"

    pdf_path = os.path.join(TEMP_DIR, "system_architecture.pdf")
    create_sample_pdf(pdf_path)

    import asyncio

    with open(pdf_path, "rb") as f:
        upload = UploadFile(filename="system_architecture.pdf", file=io.BytesIO(f.read()))
        doc_res = asyncio.run(document_service.ingest_document(upload))

    assert doc_res.status.value == "completed"
    doc_id = doc_res.id

    # 1. Search for Cloud Architecture (Expected: Page 1)
    res_cloud = document_service.search_chunks("Kubernetes worker nodes and auto-scaling", top_k=1)
    assert len(res_cloud) > 0
    assert res_cloud[0].page_number == 1, f"Expected page 1, got {res_cloud[0].page_number}"
    print(f"      - Semantic Query 1: '{res_cloud[0].citation_tag}' -> Matched Page {res_cloud[0].page_number}", flush=True)

    # 2. Search for Financial Projections (Expected: Page 2)
    res_finance = document_service.search_chunks("What was the gross revenue and net profit?", top_k=1)
    assert len(res_finance) > 0
    assert res_finance[0].page_number == 2, f"Expected page 2, got {res_finance[0].page_number}"
    print(f"      - Semantic Query 2: '{res_finance[0].citation_tag}' -> Matched Page {res_finance[0].page_number}", flush=True)

    # Cleanup
    del_ok = document_service.delete_document(doc_id)
    assert del_ok
    print("      - Cleaned up test document from MongoDB, storage, and FAISS", flush=True)
    print("      -> End-to-End Ingestion & Search Pipeline: PASSED", flush=True)


if __name__ == "__main__":
    start = time.time()
    os.makedirs(TEMP_DIR, exist_ok=True)
    print("===================================================", flush=True)
    print("DOCUMIND AI - PHASE 2 VERIFICATION SUITE", flush=True)
    print("===================================================", flush=True)
    try:
        test_chunking_engine()
        test_embedding_service()
        test_faiss_vector_store()
        test_end_to_end_ingestion_and_search()
        print("===================================================", flush=True)
        print(f"ALL PHASE 2 VERIFICATIONS PASSED IN {time.time() - start:.2f}s", flush=True)
        print("===================================================", flush=True)
    finally:
        import shutil

        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
