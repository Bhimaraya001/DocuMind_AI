"""Reusable RAG context builder for retrieved document chunks."""

from dataclasses import dataclass, field
import logging
from typing import Any, Dict, List, Optional, Sequence, Union
from app.models.chunk import DocumentChunk, SearchResultChunk

logger = logging.getLogger("documind.context_builder")


@dataclass
class StructuredContext:
    """Encapsulates structured, deduplicated context and metadata ready for prompt injection."""

    context_text: str
    source_count: int
    chunk_ids: List[str] = field(default_factory=list)
    citation_tags: List[str] = field(default_factory=list)
    is_empty: bool = False


def build_rag_context(
    chunks: Optional[Sequence[Union[SearchResultChunk, DocumentChunk, Dict[str, Any]]]] = None,
    max_char_budget: Optional[int] = None,
) -> StructuredContext:
    """Build a structured, readable context block from retrieved document chunks.

    Guarantees:
    - Preserves filename and page number for every passage.
    - Preserves unique chunk ID for provenance tracking.
    - Clearly demarcates source boundaries.
    - Deduplicates identical chunks.
    - Handles empty or None input gracefully.
    - Completely decoupled from LLM / Gemini API calls.

    Args:
        chunks: Sequence of SearchResultChunk, DocumentChunk, or raw chunk dicts.
        max_char_budget: Optional character cutoff to prevent prompt context explosion.

    Returns:
        StructuredContext dataclass.
    """
    if not chunks:
        return StructuredContext(
            context_text="",
            source_count=0,
            chunk_ids=[],
            citation_tags=[],
            is_empty=True,
        )

    formatted_passages: List[str] = []
    preserved_chunk_ids: List[str] = []
    seen_chunk_ids = set()
    seen_content_hashes = set()
    citation_tags_set = set()
    total_chars = 0

    passage_index = 1

    for chunk in chunks:
        # Normalize attributes across SearchResultChunk, DocumentChunk, or dict
        if isinstance(chunk, dict):
            chunk_id = str(chunk.get("chunk_id", f"unknown_c{passage_index}"))
            filename = str(chunk.get("filename", "unknown_document"))
            page_number = int(chunk.get("page_number", 1))
            text = str(chunk.get("text", "")).strip()
        else:
            chunk_id = getattr(chunk, "chunk_id", f"unknown_c{passage_index}")
            filename = getattr(chunk, "filename", "unknown_document")
            page_number = getattr(chunk, "page_number", 1)
            text = getattr(chunk, "text", "").strip()

        if not text:
            continue

        # Deduplication check by chunk_id or content signature
        content_sig = (filename.lower(), page_number, text)
        if chunk_id in seen_chunk_ids or content_sig in seen_content_hashes:
            logger.debug(f"Skipping duplicate chunk: {chunk_id}")
            continue

        seen_chunk_ids.add(chunk_id)
        seen_content_hashes.add(content_sig)

        citation_tag = f"[{filename}, p. {page_number}]"
        citation_tags_set.add(citation_tag)

        passage_block = (
            f"--- SOURCE PASSAGE {passage_index} [ID: {chunk_id}] ---\n"
            f"Document: {filename}\n"
            f"Page: {page_number}\n"
            f"Content:\n"
            f'"{text}"\n'
            f"----------------------------------------"
        )

        # Check character budget if specified
        if max_char_budget and (total_chars + len(passage_block)) > max_char_budget:
            logger.info(f"Context budget reached ({total_chars} chars), truncating remaining passages.")
            break

        formatted_passages.append(passage_block)
        preserved_chunk_ids.append(chunk_id)
        total_chars += len(passage_block)
        passage_index += 1

    if not formatted_passages:
        return StructuredContext(
            context_text="",
            source_count=0,
            chunk_ids=[],
            citation_tags=[],
            is_empty=True,
        )

    header = "=== CONTEXT SOURCES FOR VERIFIED ANSWER GENERATION ===\n\n"
    footer = "\n\n=== END OF CONTEXT SOURCES ==="
    final_context = header + "\n\n".join(formatted_passages) + footer

    return StructuredContext(
        context_text=final_context,
        source_count=len(formatted_passages),
        chunk_ids=preserved_chunk_ids,
        citation_tags=sorted(list(citation_tags_set)),
        is_empty=False,
    )
