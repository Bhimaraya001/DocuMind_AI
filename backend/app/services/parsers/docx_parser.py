"""DOCX document parser with structural section and synthetic page estimation."""

import logging
import os
from typing import List
import docx
from docx.table import Table
from docx.text.paragraph import Paragraph
from app.models.document import PageData
from app.services.parsers.base import BaseParser

logger = logging.getLogger("documind.docx_parser")


class DocxParser(BaseParser):
    """Extracts text from DOCX files, preserving paragraphs, tables, and page boundaries."""

    # Target character limit per synthetic page (~500 words or 3,000 characters)
    PAGE_CHAR_LIMIT = 2800

    def parse(self, file_path: str) -> List[PageData]:
        """Extract text from the DOCX file."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"DOCX file not found: {file_path}")

        try:
            doc = docx.Document(file_path)
        except Exception as e:
            raise ValueError(f"Could not open or parse DOCX file: {str(e)}")

        pages: List[PageData] = []
        current_page_text: List[str] = []
        current_char_count = 0
        current_page_number = 1

        def flush_page() -> None:
            nonlocal current_page_text, current_char_count, current_page_number
            if current_page_text:
                full_text = "\n\n".join(current_page_text).strip()
                if full_text:
                    pages.append(
                        PageData(
                            page_number=current_page_number,
                            text=full_text,
                            char_count=len(full_text),
                            is_ocr=False,
                        )
                    )
                    current_page_number += 1
            current_page_text = []
            current_char_count = 0

        # Iterate over all body elements in true visual document order
        for child in doc.element.body:
            if child.tag.endswith("p"):
                paragraph = Paragraph(child, doc)
                text = paragraph.text.strip()

                # Check for explicit hard page break in paragraph XML
                has_page_break = False
                for run in paragraph.runs:
                    if "w:br" in run._element.xml and 'type="page"' in run._element.xml:
                        has_page_break = True
                        break

                if has_page_break:
                    flush_page()

                if text:
                    current_page_text.append(text)
                    current_char_count += len(text)
                    if current_char_count >= self.PAGE_CHAR_LIMIT:
                        flush_page()

            elif child.tag.endswith("tbl"):
                table = Table(child, doc)
                table_rows: List[str] = []
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_cells:
                        table_rows.append(" | ".join(row_cells))

                if table_rows:
                    table_text = "\n".join(table_rows)
                    current_page_text.append(f"[Table Content]:\n{table_text}")
                    current_char_count += len(table_text)
                    if current_char_count >= self.PAGE_CHAR_LIMIT:
                        flush_page()

        # Flush any remaining page content
        flush_page()

        # If document was completely empty, provide an empty page 1
        if not pages:
            pages.append(PageData(page_number=1, text="", char_count=0, is_ocr=False))

        logger.info(
            f"Parsed DOCX: '{os.path.basename(file_path)}' into {len(pages)} page(s)"
        )
        return pages


docx_parser = DocxParser()
