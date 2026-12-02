"""Application configuration and environment settings management."""

from functools import lru_cache
import os
import re
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """DocuMind AI application settings loaded from environment or .env files."""

    # Project metadata
    PROJECT_NAME: str = "DocuMind AI"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = True

    # CORS Settings
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Database Configuration
    MONGODB_URI: str = Field(default="mongodb://127.0.0.1:27017")
    DATABASE_NAME: str = Field(default="documind_ai")
    MONGODB_CONNECT_TIMEOUT_MS: int = 1000
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = 1000

    # Google Gemini API
    GEMINI_API_KEY: str = Field(default="")

    # OCR and System Binaries
    TESSERACT_CMD: str = Field(
        default="C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
    )
    POPPLER_PATH: str = Field(default="")

    # Pydantic Settings Configuration
    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def is_gemini_configured(self) -> bool:
        """Returns True if a plausible Gemini API key is configured."""
        key = self.GEMINI_API_KEY.strip()
        return bool(key) and key != "your_gemini_api_key_here"

    @property
    def is_tesseract_available(self) -> bool:
        """Checks if the configured Tesseract binary exists."""
        return os.path.exists(self.TESSERACT_CMD)

   
    @property
    def is_poppler_configured(self) -> bool:
        """Checks if Poppler utilities are available."""
        if self.POPPLER_PATH.strip():
            return os.path.exists(self.POPPLER_PATH)

        from shutil import which
        return which("pdfinfo") is not None and which("pdftoppm") is not None

    @property
    def masked_mongodb_uri(self) -> str:
        """Returns the MongoDB URI with username and password redacted."""
        if not self.MONGODB_URI:
            return ""
        # Mask user:pass in mongodb://user:pass@host:port or mongodb+srv://...
        masked = re.sub(
            r"(mongodb(?:\+srv)?://)([^:@\s]+):([^@\s]+)@",
            r"\1***:***@",
            self.MONGODB_URI,
        )
        return masked


@lru_cache()
def get_settings() -> Settings:
    """Return a cached singleton instance of application settings."""
    return Settings()
