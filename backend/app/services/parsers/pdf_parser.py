"""PDF document parser using PyMuPDF with OCR fallback for scanned pages."""

import logging
import os
from typing import List
import pymupdf
from app.models.document import PageData
from app.services.parsers.base import BaseParser
from app.services.parsers.ocr_service import ocr_service

logger = logging.getLogger("documind.pdf_parser")


class PDFParser(BaseParser):
    """Extracts text from PDF documents page by page, routing scanned pages to OCR."""

    def __init__(self, min_char_threshold: int = 50) -> None:
        """Args:

        min_char_threshold: If page text characters are fewer than this and
        images exist, trigger OCR fallback.
        """
        self.min_char_threshold = min_char_threshold

    def parse(self, file_path: str) -> List[PageData]:
        """Extract text from all pages in the PDF file."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        pages: List[PageData] = []

        try:
            doc = pymupdf.open(file_path)
        except Exception as e:
            raise ValueError(f"Could not open or parse PDF file: {str(e)}")

        try:
            total_pages = len(doc)
            logger.info(f"Parsing PDF: '{os.path.basename(file_path)}' ({total_pages} pages)")

            for idx, page in enumerate(doc):
                page_number = idx + 1
                text = page.get_text("text").strip()
                is_ocr = False

                # Heuristic: Detect scanned or image-dominated page
                images_on_page = page.get_images()
                is_scanned_candidate = (
                    len(text) < self.min_char_threshold and len(images_on_page) > 0
                )

                if is_scanned_candidate and ocr_service.is_available:
                    logger.info(
                        f"Page {page_number} has low text density ({len(text)} chars) "
                        f"and {len(images_on_page)} image(s). Triggering OCR fallback..."
                    )
                    ocr_text = ocr_service.ocr_pdf_page(file_path, page_number)
                    if ocr_text and len(ocr_text) > len(text):
                        text = ocr_text
                        is_ocr = True

                pages.append(
                    PageData(
                        page_number=page_number,
                        text=text,
                        char_count=len(text),
                        is_ocr=is_ocr,
                    )
                )

            return pages
        finally:
            doc.close()


pdf_parser = PDFParser()
