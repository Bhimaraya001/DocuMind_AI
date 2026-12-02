"""Citation parser, validation, and anti-hallucination verification engine."""

import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union
from app.models.chat import CitationItem, CitationValidationResult
from app.models.chunk import DocumentChunk, SearchResultChunk

logger = logging.getLogger("documind.citation_engine")

# Regex to capture inline citation tags, e.g. [Report.pdf, p. 4], [doc_123, page 2], [File (v2).docx, pg. 1]
CITATION_PATTERN = re.compile(
    r"\[\s*([^\]\[,\n]+?)\s*,\s*(?:p(?:age|g)?\.?\s*)(-?\d+)\s*\]",
    re.IGNORECASE,
)


class CitationEngine:
    """Extracts inline citation references from answers and validates them against retrieved source metadata."""

    @staticmethod
    def _normalize_source(
        source: Union[SearchResultChunk, DocumentChunk, Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """Extract normalized source metadata from chunk models or dicts."""
        if isinstance(source, dict):
            doc_id = str(source.get("document_id", "")).strip()
            chunk_id = str(source.get("chunk_id", "")).strip() or None
            filename = str(source.get("filename", "")).strip()
            raw_page = source.get("page_number")
            text = str(source.get("text", "")).strip()
        else:
            doc_id = str(getattr(source, "document_id", "") or "").strip()
            chunk_id = str(getattr(source, "chunk_id", "") or "").strip() or None
            filename = str(getattr(source, "filename", "") or "").strip()
            raw_page = getattr(source, "page_number", None)
            text = str(getattr(source, "text", "") or "").strip()

        try:
            page_number = int(raw_page)
        except (TypeError, ValueError):
            return None

        if page_number <= 0 or (not doc_id and not filename):
            return None

        return {
            "document_id": doc_id,
            "chunk_id": chunk_id,
            "filename": filename,
            "page_number": page_number,
            "text": text,
        }

    def _build_source_index(
        self,
        retrieved_sources: Optional[Sequence[Union[SearchResultChunk, DocumentChunk, Dict[str, Any]]]],
    ) -> Tuple[
        Dict[Tuple[str, int], Dict[str, Any]],
        Dict[Tuple[str, int], Dict[str, Any]],
        Set[str],
        Set[str],
    ]:
        """Build fast lookup maps keyed by (document_id, page_number) and (filename, page_number)."""
        by_doc_id_page: Dict[Tuple[str, int], Dict[str, Any]] = {}
        by_filename_page: Dict[Tuple[str, int], Dict[str, Any]] = {}
        known_doc_ids: Set[str] = set()
        known_filenames: Set[str] = set()

        for raw_source in retrieved_sources or []:
            meta = self._normalize_source(raw_source)
            if not meta:
                continue

            doc_id = meta["document_id"]
            filename = meta["filename"]
            page_num = meta["page_number"]

            if doc_id:
                known_doc_ids.add(doc_id)
                by_doc_id_page.setdefault((doc_id, page_num), meta)

            if filename:
                norm_name = filename.lower()
                known_filenames.add(norm_name)
                by_filename_page.setdefault((norm_name, page_num), meta)

        return by_doc_id_page, by_filename_page, known_doc_ids, known_filenames

    def validate_citations(
        self,
        generated_answer: Optional[str],
        retrieved_sources: Optional[Sequence[Union[SearchResultChunk, DocumentChunk, Dict[str, Any]]]],
    ) -> CitationValidationResult:
        """Validate all inline citations in an answer against retrieved source document IDs and page numbers.

        - Preserves multiple unique valid citations in appearance order.
        - Rejects/flags citations whose document ID, filename, or page number is absent from retrieved sources.
        - Handles answers with zero valid citations without fabricating fallback citations.
        """
        answer_text = (generated_answer or "").strip()
        by_doc_id_page, by_filename_page, known_doc_ids, known_filenames = self._build_source_index(
            retrieved_sources
        )

        valid_citations: List[CitationItem] = []
        rejected_citations: List[CitationItem] = []
        all_citations: List[CitationItem] = []
        seen_raw: Set[Tuple[str, int]] = set()
        seen_verified_keys: Set[Tuple[str, int]] = set()

        for raw_identifier, raw_page in CITATION_PATTERN.findall(answer_text):
            identifier = raw_identifier.strip()
            page_number = int(raw_page)
            raw_key = (identifier.lower(), page_number)
            if raw_key in seen_raw:
                continue
            seen_raw.add(raw_key)

            if page_number <= 0:
                rejected = CitationItem(
                    document_id=identifier if identifier in known_doc_ids else None,
                    filename=identifier,
                    page_number=page_number,
                    tag=f"[{identifier}, p. {page_number}]",
                    snippet=None,
                    is_verified=False,
                    rejection_reason=f"Invalid page number ({page_number}); must be a positive integer.",
                )
                rejected_citations.append(rejected)
                all_citations.append(rejected)
                continue

            matched = by_doc_id_page.get((identifier, page_number)) or by_filename_page.get(
                (identifier.lower(), page_number)
            )

            # Verify source existence in retrieved metadata
            if matched:
                verified_dedup_key = (
                    matched["document_id"] or matched["filename"].lower(),
                    page_number,
                )
                if verified_dedup_key in seen_verified_keys:
                    continue
                seen_verified_keys.add(verified_dedup_key)

                canonical_name = matched["filename"] or matched["document_id"] or identifier
                verified = CitationItem(
                    document_id=matched["document_id"] or None,
                    chunk_id=matched["chunk_id"],
                    filename=canonical_name,
                    page_number=page_number,
                    tag=f"[{canonical_name}, p. {page_number}]",
                    snippet=matched["text"][:200] if matched["text"] else None,
                    is_verified=True,
                    rejection_reason=None,
                )
                valid_citations.append(verified)
                all_citations.append(verified)
            else:
                if identifier in known_doc_ids or identifier.lower() in known_filenames:
                    reason = (
                        f"Page {page_number} of '{identifier}' was not found in retrieved sources."
                    )
                else:
                    reason = f"Source '{identifier}' was not found in retrieved sources."

                rejected = CitationItem(
                    document_id=identifier if identifier in known_doc_ids else None,
                    filename=identifier,
                    page_number=page_number,
                    tag=f"[{identifier}, p. {page_number}]",
                    snippet=None,
                    is_verified=False,
                    rejection_reason=reason,
                )
                rejected_citations.append(rejected)
                all_citations.append(rejected)
                logger.warning(f"Rejected ungrounded citation [{identifier}, p. {page_number}]: {reason}")

        has_valid = len(valid_citations) > 0
        has_invalid = len(rejected_citations) > 0

        if has_valid and has_invalid:
            status = "partial"
        elif has_valid:
            status = "verified"
        elif has_invalid:
            status = "unverified"
        else:
            status = "no_citations"

        return CitationValidationResult(
            answer=answer_text,
            citations=valid_citations,
            rejected_citations=rejected_citations,
            all_citations=all_citations,
            has_valid_citations=has_valid,
            has_invalid_citations=has_invalid,
            validation_status=status,
        )

    def extract_and_verify_citations(
        self,
        generated_answer: str,
        retrieved_sources: List[SearchResultChunk],
    ) -> List[CitationItem]:
        """Parse all citation tags in the answer and validate each against retrieved sources."""
        return self.validate_citations(
            generated_answer=generated_answer,
            retrieved_sources=retrieved_sources,
        ).all_citations


citation_engine = CitationEngine()
