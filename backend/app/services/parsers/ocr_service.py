"""OCR extraction service using Tesseract and pdf2image."""

import logging
import os
from typing import Optional
from PIL import Image
import pytesseract
from app.core.config import get_settings

logger = logging.getLogger("documind.ocr")


class OCRService:
    """Provides Optical Character Recognition for scanned documents and images."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._configure_tesseract()

    def _configure_tesseract(self) -> None:
        """Set the tesseract binary path if it exists."""
        if self.settings.is_tesseract_available:
            pytesseract.pytesseract.tesseract_cmd = self.settings.TESSERACT_CMD
            logger.info(f"Tesseract OCR configured at: {self.settings.TESSERACT_CMD}")
        else:
            logger.warning(
                f"Tesseract OCR binary not found at '{self.settings.TESSERACT_CMD}'. "
                "OCR fallback will be disabled until installed."
            )

    @property
    def is_available(self) -> bool:
        """Check if Tesseract binary is accessible."""
        return self.settings.is_tesseract_available

    def ocr_image(self, image: Image.Image) -> str:
        """Extract text from a PIL Image using Tesseract OCR.

        Args:
            image: PIL Image object.

        Returns:
            Extracted text string.
        """
        if not self.is_available:
            logger.warning("OCR requested but Tesseract binary is not installed.")
            return ""

        try:
            # Run Tesseract with English text model and standard layout analysis
            text = pytesseract.image_to_string(image, lang="eng")
            return text.strip()
        except Exception as e:
            logger.error(f"Failed to perform OCR on image: {str(e)}")
            return ""

    def ocr_pdf_page(self, pdf_path: str, page_number: int) -> str:
        """Convert a specific PDF page to image and extract text via OCR.

        Args:
            pdf_path: Path to the PDF file.
            page_number: 1-indexed page number to extract.

        Returns:
            Extracted text from the scanned page.
        """
        if not self.is_available:
            logger.warning("OCR requested but Tesseract binary is not installed.")
            return ""

        try:
            from pdf2image import convert_from_path

            poppler_kwargs = {}
            if self.settings.is_poppler_configured:
                poppler_kwargs["poppler_path"] = self.settings.POPPLER_PATH

            # Convert only the requested single page (first_page and last_page are 1-indexed)
            images = convert_from_path(
                pdf_path,
                first_page=page_number,
                last_page=page_number,
                dpi=300,
                **poppler_kwargs,
            )

            if not images:
                return ""

            return self.ocr_image(images[0])
        except Exception as e:
            logger.warning(
                f"pdf2image conversion failed for page {page_number} (Poppler may be missing): {str(e)}"
            )
            return ""


ocr_service = OCRService()
