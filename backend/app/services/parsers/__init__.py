"""Document parsers package."""

from app.services.parsers.base import BaseParser
from app.services.parsers.docx_parser import DocxParser, docx_parser
from app.services.parsers.ocr_service import OCRService, ocr_service
from app.services.parsers.pdf_parser import PDFParser, pdf_parser

__all__ = [
    "BaseParser",
    "PDFParser",
    "pdf_parser",
    "DocxParser",
    "docx_parser",
    "OCRService",
    "ocr_service",
]
