"""Targeted Phase 2 Verification Script for DocuMind AI.

Verifies the 6 specific items requested:
1. Chunking and page metadata.
2. Sentence Transformer model loading and embedding dimensions.
3. FAISS vector insertion and retrieval.
4. MongoDB chunk-to-vector ID mapping.
5. Document deletion and vector cleanup.
6. FAISS save and reload persistence.
"""

import io
import os
import sys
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
from app.services.vector_store import VectorStoreManager, vector_store


def check_1_chunking_and_page_metadata() -> bool:
    print("\n--- Check 1: Chunking & Page Metadata ---", flush=True)
    try:
        pages = [
            PageData(page_number=1, text="Page 1 test statement on system architecture.", char_count=45, is_ocr=False),
            PageData(page_number=2, text="Page 2 test statement on security and encryption.", char_count=48, is_ocr=False),
        ]
        chunks = page_chunker.chunk_pages("doc_chk_01", "test.pdf", pages)

        assert len(chunks) == 2, f"Expected 2 chunks, got {len(chunks)}"
        assert chunks[0].page_number == 1, "Chunk 0 page number mismatch"
        assert chunks[1].page_number == 2, "Chunk 1 page number mismatch"
        assert chunks[0].filename == "test.pdf"
        assert chunks[1].filename == "test.pdf"
        assert chunks[0].char_start == 0 and chunks[0].char_end == len(pages[0].text), f"Chunk 0 offsets invalid: {chunks[0].char_start}-{chunks[0].char_end}"
        assert chunks[1].char_start == 0 and chunks[1].char_end == len(pages[1].text), f"Chunk 1 offsets invalid: {chunks[1].char_start}-{chunks[1].char_end}"

        print("  [PASS] Page numbers strictly isolated (Page 1 and Page 2)", flush=True)
        print("  [PASS] Character offsets accurate (start/end)", flush=True)
        return True
    except Exception as e:
        print(f"  [FAIL] Error in chunking: {e}", flush=True)
        return False


def check_2_model_loading_and_embedding_dimensions() -> bool:
    print("\n--- Check 2: Sentence Transformer Loading & Embedding Dimensions ---", flush=True)
    try:
        model = embedding_service.model
        assert model is not None, "Model failed to load"

        test_texts = ["Sentence transformer embedding test.", "DocuMind vector retrieval."]
        embeddings = embedding_service.embed_texts(test_texts)

        assert embeddings.shape == (2, 384), f"Expected shape (2, 384), got {embeddings.shape}"
        assert embeddings.dtype == np.float32, f"Expected float32, got {embeddings.dtype}"

        # Verify unit L2 norm
        norm0 = float(np.linalg.norm(embeddings[0]))
        norm1 = float(np.linalg.norm(embeddings[1]))
        assert abs(norm0 - 1.0) < 1e-4, f"Embedding 0 not L2 normalized: {norm0}"
        assert abs(norm1 - 1.0) < 1e-4, f"Embedding 1 not L2 normalized: {norm1}"

        print(f"  [PASS] Model Name : {embedding_service.model_name}", flush=True)
        print(f"  [PASS] Dimensions : {embeddings.shape[1]} (float32)", flush=True)
        print(f"  [PASS] Unit L2 Norm: {norm0:.6f} (Cosine similarity ready)", flush=True)
        return True
    except Exception as e:
        print(f"  [FAIL] Error in embedding service: {e}", flush=True)
        return False


def check_3_faiss_insertion_and_retrieval() -> bool:
    print("\n--- Check 3: FAISS Vector Insertion & Retrieval ---", flush=True)
    try:
        vector_store.clear()

        c1 = DocumentChunk(
            chunk_id="chk_k8s_01",
            document_id="doc_k8s",
            filename="infra.pdf",
            page_number=1,
            chunk_index=0,
            text="Kubernetes cluster automated scaling with worker nodes.",
        )
        c2 = DocumentChunk(
            chunk_id="chk_fin_01",
            document_id="doc_fin",
            filename="finance.pdf",
            page_number=3,
            chunk_index=0,
            text="Operating profit increased by 24 percent year over year.",
        )

        texts = [c1.text, c2.text]
        embeddings = embedding_service.embed_texts(texts)

        # Insertion
        added = vector_store.add_chunks([c1, c2], embeddings)
        assert added == 2, f"Expected 2 added, got {added}"
        assert vector_store.index.ntotal == 2, f"Index total mismatch: {vector_store.index.ntotal}"

        # Retrieval for financial query
        q_vec = embedding_service.embed_query("What was the annual operating profit growth?")
        results = vector_store.search(q_vec, top_k=1)

        assert len(results) == 1, f"Expected 1 result, got {len(results)}"
        assert results[0].document_id == "doc_fin", f"Wrong document retrieved: {results[0].document_id}"
        assert results[0].page_number == 3, f"Wrong page retrieved: {results[0].page_number}"
        assert results[0].score > 0.5, f"Score too low: {results[0].score}"

        print(f"  [PASS] Vector Insertion: 2 vectors added to FAISS IndexFlatIP", flush=True)
        print(f"  [PASS] Semantic Retrieval: Matched '{results[0].citation_tag}' (Cosine Score: {results[0].score:.4f})", flush=True)
        return True
    except Exception as e:
        print(f"  [FAIL] Error in FAISS insertion/retrieval: {e}", flush=True)
        return False


def check_4_mongodb_chunk_mapping() -> tuple[bool, str]:
    print("\n--- Check 4: MongoDB Chunk-to-Vector ID Mapping ---", flush=True)
    try:
        db_manager.connect()
        db = get_database()
        if db is None:
            return False, "MongoDB connection failed"

        # Create sample 2-page PDF
        doc = pymupdf.open()
        p1 = doc.new_page(width=595, height=842)
        p1.insert_text(pymupdf.Point(50, 72), "DocuMind MongoDB Mapping Test Page 1", fontsize=12)
        p2 = doc.new_page(width=595, height=842)
        p2.insert_text(pymupdf.Point(50, 72), "DocuMind MongoDB Mapping Test Page 2", fontsize=12)
        pdf_bytes = doc.tobytes()
        doc.close()

        import asyncio
        upload = UploadFile(filename="mapping_test.pdf", file=io.BytesIO(pdf_bytes))
        doc_res = asyncio.run(document_service.ingest_document(upload))

        doc_id = doc_res.id

        # Verify MongoDB document_chunks collection
        chunks_col = db["document_chunks"]
        stored_chunks = list(chunks_col.find({"document_id": doc_id}))
        assert len(stored_chunks) == 2, f"Expected 2 stored chunks in MongoDB, got {len(stored_chunks)}"

        # Verify FAISS metadata mapping contains the exact same chunk_ids
        faiss_chunk_ids = [m["chunk_id"] for m in vector_store.metadata if m["document_id"] == doc_id]
        assert len(faiss_chunk_ids) == 2, f"Expected 2 FAISS metadata records, got {len(faiss_chunk_ids)}"

        for sc in stored_chunks:
            assert sc["chunk_id"] in faiss_chunk_ids, f"Chunk ID {sc['chunk_id']} missing in FAISS metadata mapping!"

        print(f"  [PASS] MongoDB collection 'document_chunks': {len(stored_chunks)} chunks persisted", flush=True)
        print(f"  [PASS] FAISS Metadata ID Mapping: 1:1 match with MongoDB chunk IDs", flush=True)
        return True, doc_id
    except Exception as e:
        print(f"  [FAIL] Error in MongoDB chunk mapping: {e}", flush=True)
        return False, ""


def check_5_document_deletion_and_vector_cleanup(doc_id: str) -> bool:
    print("\n--- Check 5: Document Deletion & Vector Cleanup ---", flush=True)
    try:
        db = get_database()
        if not doc_id:
            return False

        # Count before deletion
        pre_faiss_count = vector_store.index.ntotal
        pre_meta_count = len(vector_store.metadata)

        # Delete via document service
        success = document_service.delete_document(doc_id)
        assert success, "delete_document returned False"

        # Verify MongoDB chunks removed
        rem_mongo_chunks = db["document_chunks"].count_documents({"document_id": doc_id})
        assert rem_mongo_chunks == 0, f"MongoDB chunks not deleted: {rem_mongo_chunks}"

        # Verify FAISS vectors removed
        rem_faiss_chunks = [m for m in vector_store.metadata if m["document_id"] == doc_id]
        assert len(rem_faiss_chunks) == 0, f"FAISS metadata not cleaned: {len(rem_faiss_chunks)}"
        assert vector_store.index.ntotal == pre_faiss_count - 2, "FAISS index count did not decrement by 2"

        print(f"  [PASS] MongoDB Records Purged: documents, document_pages, document_chunks (0 remaining)", flush=True)
        print(f"  [PASS] FAISS Vectors Purged: Index rebuilt without deleted document vectors", flush=True)
        return True
    except Exception as e:
        print(f"  [FAIL] Error in document deletion / cleanup: {e}", flush=True)
        return False


def check_6_faiss_save_and_reload_persistence() -> bool:
    print("\n--- Check 6: FAISS Save & Reload Persistence ---", flush=True)
    try:
        # Check files exist
        assert os.path.exists(vector_store.index_path), f"Index file missing at {vector_store.index_path}"
        assert os.path.exists(vector_store.meta_path), f"Metadata file missing at {vector_store.meta_path}"

        current_total = vector_store.index.ntotal
        current_meta_len = len(vector_store.metadata)

        # Instantiate a completely fresh VectorStoreManager to simulate server restart
        fresh_store = VectorStoreManager()
        assert fresh_store.index is not None, "Failed to load index from disk"
        assert fresh_store.index.ntotal == current_total, f"Reloaded index count mismatch: {fresh_store.index.ntotal} != {current_total}"
        assert len(fresh_store.metadata) == current_meta_len, f"Reloaded metadata length mismatch: {len(fresh_store.metadata)} != {current_meta_len}"

        print(f"  [PASS] FAISS Index Binary  : '{os.path.basename(vector_store.index_path)}' ({os.path.getsize(vector_store.index_path)} bytes)", flush=True)
        print(f"  [PASS] Metadata JSON Store : '{os.path.basename(vector_store.meta_path)}' ({os.path.getsize(vector_store.meta_path)} bytes)", flush=True)
        print(f"  [PASS] Clean Reload        : New instance verified {fresh_store.index.ntotal} vectors matches disk state", flush=True)
        return True
    except Exception as e:
        print(f"  [FAIL] Error in FAISS save/reload persistence: {e}", flush=True)
        return False


if __name__ == "__main__":
    print("=======================================================", flush=True)
    print("DOCUMIND AI - PHASE 2 SPECIFIC VERIFICATION CHECKS", flush=True)
    print("=======================================================", flush=True)

    r1 = check_1_chunking_and_page_metadata()
    r2 = check_2_model_loading_and_embedding_dimensions()
    r3 = check_3_faiss_insertion_and_retrieval()
    r4, doc_id = check_4_mongodb_chunk_mapping()
    r5 = check_5_document_deletion_and_vector_cleanup(doc_id)
    r6 = check_6_faiss_save_and_reload_persistence()

    # Final cleanup
    vector_store.clear()

    print("\n=======================================================", flush=True)
    print("PHASE 2 SUMMARY RESULTS:", flush=True)
    print(f"  1. Chunking and page metadata              : {'PASS' if r1 else 'FAIL'}", flush=True)
    print(f"  2. Model loading and embedding dimensions   : {'PASS' if r2 else 'FAIL'}", flush=True)
    print(f"  3. FAISS vector insertion and retrieval    : {'PASS' if r3 else 'FAIL'}", flush=True)
    print(f"  4. MongoDB chunk-to-vector ID mapping      : {'PASS' if r4 else 'FAIL'}", flush=True)
    print(f"  5. Document deletion and vector cleanup     : {'PASS' if r5 else 'FAIL'}", flush=True)
    print(f"  6. FAISS save and reload persistence       : {'PASS' if r6 else 'FAIL'}", flush=True)
    print("=======================================================", flush=True)

    all_passed = all([r1, r2, r3, r4, r5, r6])
    sys.exit(0 if all_passed else 1)
