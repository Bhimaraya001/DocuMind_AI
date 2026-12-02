"""Abstract base class for document parsers."""

from abc import ABC, abstractmethod
import os
from typing import List
from app.models.document import PageData


class BaseParser(ABC):
    """Abstract interface that all format-specific document parsers must implement."""

    @abstractmethod
    def parse(self, file_path: str) -> List[PageData]:
        """Extract text from the specified document file.

        Args:
            file_path: Absolute or relative path to the document file.

        Returns:
            A list of PageData objects, each representing an extracted page with 1-indexed numbering.

        Raises:
            FileNotFoundError: If the specified file does not exist.
            ValueError: If the file is corrupt or cannot be parsed.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Document file not found at: {file_path}")
