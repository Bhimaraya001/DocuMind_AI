"""Page-aware semantic text chunking engine."""

import logging
import re
from typing import List
from app.models.chunk import DocumentChunk
from app.models.document import PageData

logger = logging.getLogger("documind.chunking")


class PageAwareChunker:
    """Recursively splits document text into semantic chunks while strictly preserving page provenance."""

    def __init__(self, chunk_size: int = 700, chunk_overlap: int = 100) -> None:
        """Args:

        chunk_size: Target maximum characters per chunk (approx. 100-150 words).
        chunk_overlap: Overlap characters between consecutive chunks on the same
        page.
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def _split_text(self, text: str) -> List[tuple[str, int, int]]:
        """Split page text recursively on paragraphs, sentences, and words.

        Returns list of (chunk_text, start_char, end_char) tuples.
        """
        text = text.strip()
        if not text:
            return []

        if len(text) <= self.chunk_size:
            return [(text, 0, len(text))]

        chunks: List[tuple[str, int, int]] = []
        start = 0
        total_len = len(text)

        while start < total_len:
            end = min(start + self.chunk_size, total_len)

            if end < total_len:
                # Look for natural breaking points near the end
                # Try paragraph break first
                para_break = text.rfind("\n\n", start, end)
                if para_break != -1 and para_break > start + (self.chunk_size // 2):
                    end = para_break + 2
                else:
                    # Try sentence break (. followed by space or newline)
                    sentence_match = list(re.finditer(r"\.\s+", text[start:end]))
                    if sentence_match:
                        last_sent = sentence_match[-1]
                        if last_sent.end() > (self.chunk_size // 2):
                            end = start + last_sent.end()
                    else:
                        # Try word space
                        space_break = text.rfind(" ", start, end)
                        if space_break != -1 and space_break > start + (self.chunk_size // 2):
                            end = space_break + 1

            chunk_content = text[start:end].strip()
            if chunk_content:
                chunks.append((chunk_content, start, end))

            # Move forward taking overlap into account
            if end >= total_len:
                break
            step = (end - start) - self.chunk_overlap
            if step <= 0:
                step = self.chunk_size // 2
            start += step

        return chunks

    def chunk_pages(
        self, document_id: str, filename: str, pages: List[PageData]
    ) -> List[DocumentChunk]:
        """Convert a list of PageData objects into semantic DocumentChunks with exact page tags."""
        all_chunks: List[DocumentChunk] = []
        global_chunk_idx = 0

        for page in pages:
            raw_text = page.text.strip()
            if not raw_text:
                continue

            page_splits = self._split_text(raw_text)
            for chunk_text, c_start, c_end in page_splits:
                chunk_id = f"{document_id}_p{page.page_number}_c{global_chunk_idx}"
                all_chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        document_id=document_id,
                        filename=filename,
                        page_number=page.page_number,
                        chunk_index=global_chunk_idx,
                        text=chunk_text,
                        char_start=c_start,
                        char_end=c_end,
                        metadata={
                            "is_ocr": page.is_ocr,
                            "char_count": len(chunk_text),
                        },
                    )
                )
                global_chunk_idx += 1

        logger.info(
            f"Chunked document '{filename}' ({len(pages)} pages) into {len(all_chunks)} semantic chunks"
        )
        return all_chunks


page_chunker = PageAwareChunker()
