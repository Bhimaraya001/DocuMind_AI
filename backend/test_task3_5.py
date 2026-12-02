"""Unit tests for Phase 3, Task 3.5: Citation Validation."""

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.models.chat import CitationValidationResult
from app.models.chunk import SearchResultChunk
from app.services.citation_engine import citation_engine


def _sample_sources() -> list[SearchResultChunk]:
    return [
        SearchResultChunk(
            chunk_id="doc1_p2_c0",
            document_id="doc_security_001",
            filename="Security_Whitepaper.pdf",
            page_number=2,
            text="Customer document embeddings are encrypted at rest using AES-256 GCM.",
            score=0.94,
            citation_tag="[Security_Whitepaper.pdf, p. 2]",
        ),
        SearchResultChunk(
            chunk_id="doc1_p5_c1",
            document_id="doc_security_001",
            filename="Security_Whitepaper.pdf",
            page_number=5,
            text="All external API traffic requires TLS 1.3 transport encryption.",
            score=0.89,
            citation_tag="[Security_Whitepaper.pdf, p. 5]",
        ),
        SearchResultChunk(
            chunk_id="doc2_p1_c0",
            document_id="doc_compliance_002",
            filename="Compliance_Guide.docx",
            page_number=1,
            text="Audit logs are retained for 365 days in immutable storage.",
            score=0.85,
            citation_tag="[Compliance_Guide.docx, p. 1]",
        ),
    ]


def test_valid_single_and_multiple_citations() -> None:
    sources = _sample_sources()
    answer = (
        "Embeddings use AES-256 GCM [Security_Whitepaper.pdf, p. 2], "
        "traffic uses TLS 1.3 [Security_Whitepaper.pdf, p. 5], and "
        "audit logs are kept for 365 days [doc_compliance_002, p. 1]. "
        "Repeating AES-256 [Security_Whitepaper.pdf, p. 2]."
    )

    result = citation_engine.validate_citations(answer, sources)

    assert isinstance(result, CitationValidationResult)
    assert result.answer == answer
    assert result.validation_status == "verified"
    assert result.has_valid_citations is True
    assert result.has_invalid_citations is False
    assert len(result.rejected_citations) == 0

    # Preserves all 3 distinct citations in order, deduplicates repeat
    assert len(result.citations) == 3
    assert [(c.document_id, c.page_number) for c in result.citations] == [
        ("doc_security_001", 2),
        ("doc_security_001", 5),
        ("doc_compliance_002", 1),
    ]
    assert result.citations[0].chunk_id == "doc1_p2_c0"
    assert result.citations[2].filename == "Compliance_Guide.docx"
    assert all(c.is_verified is True and c.snippet for c in result.citations)
    print("1. Valid single, document_id, and multiple citations: PASSED", flush=True)


def test_missing_citations_no_fabrication() -> None:
    sources = _sample_sources()
    answer = "The provided documents do not contain sufficient information to answer this question."

    result = citation_engine.validate_citations(answer, sources)

    assert result.validation_status == "no_citations"
    assert result.has_valid_citations is False
    assert result.has_invalid_citations is False
    assert result.citations == []
    assert result.rejected_citations == []
    assert result.all_citations == []
    print("2. Missing citations handling (no fake fallback): PASSED", flush=True)


def test_invalid_page_references_and_unknown_sources() -> None:
    sources = _sample_sources()
    answer = (
        "Valid encryption note [Security_Whitepaper.pdf, p. 2]. "
        "Non-existent page [Security_Whitepaper.pdf, p. 99]. "
        "Invalid zero page [Security_Whitepaper.pdf, p. 0]. "
        "Unknown document [Unknown_Report.pdf, p. 1]. "
        "Unknown document ID [doc_missing_999, p. 2]."
    )

    result = citation_engine.validate_citations(answer, sources)

    assert result.validation_status == "partial"
    assert result.has_valid_citations is True
    assert result.has_invalid_citations is True
    assert len(result.citations) == 1
    assert result.citations[0].page_number == 2
    assert result.citations[0].document_id == "doc_security_001"

    assert len(result.rejected_citations) == 4
    assert all(c.is_verified is False and c.rejection_reason for c in result.rejected_citations)
    reasons = [c.rejection_reason or "" for c in result.rejected_citations]
    assert "Page 99" in reasons[0]
    assert "Invalid page number" in reasons[1]
    assert "not found in retrieved sources" in reasons[2]
    assert "not found in retrieved sources" in reasons[3]
    print("3. Invalid page references & unknown document rejection: PASSED", flush=True)


def test_only_invalid_citations_and_empty_sources() -> None:
    sources = _sample_sources()
    bad_answer = "Invented fact [doc_security_001, p. 42] and [Ghost.pdf, p. 3]."

    result = citation_engine.validate_citations(bad_answer, sources)
    assert result.validation_status == "unverified"
    assert result.has_valid_citations is False
    assert result.has_invalid_citations is True
    assert result.citations == []
    assert len(result.rejected_citations) == 2

    # Empty retrieved sources should also reject cited documents
    empty_src_res = citation_engine.validate_citations(
        "Claim [Security_Whitepaper.pdf, p. 2].", []
    )
    assert empty_src_res.validation_status == "unverified"
    assert empty_src_res.has_valid_citations is False
    assert len(empty_src_res.rejected_citations) == 1

    # Backward-compatible helper still returns all extracted CitationItems
    legacy_list = citation_engine.extract_and_verify_citations(bad_answer, sources)
    assert len(legacy_list) == 2
    assert all(not item.is_verified for item in legacy_list)
    print("4. Unverified-only, empty-sources, and legacy wrapper: PASSED", flush=True)


if __name__ == "__main__":
    print("=======================================================", flush=True)
    print("TASK 3.5: CITATION VALIDATION UNIT TESTS", flush=True)
    print("=======================================================", flush=True)
    test_valid_single_and_multiple_citations()
    test_missing_citations_no_fabrication()
    test_invalid_page_references_and_unknown_sources()
    test_only_invalid_citations_and_empty_sources()
    print("=======================================================", flush=True)
    print("TASK 3.5 ALL UNIT TESTS PASSED", flush=True)
    print("=======================================================", flush=True)
