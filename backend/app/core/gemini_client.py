"""Reusable Google Gemini client initialization and configuration module."""

import logging
from typing import Any, Dict, Optional
from google import genai
from app.core.config import get_settings

logger = logging.getLogger("documind.gemini_client")


class GeminiClientManager:
    """Manages the lifecycle and safe initialization of the Google GenAI SDK client."""

    DEFAULT_MODEL = "gemini-3.5-flash-lite"

    def __init__(self) -> None:
        self._client: Optional[genai.Client] = None

    def get_client(self) -> Optional[genai.Client]:
        """Obtain a reusable GenAI client instance.

        Returns:
            genai.Client if configured and initialized, otherwise None.
        """
        if self._client is not None:
            return self._client

        settings = get_settings()

        if not settings.is_gemini_configured:
            logger.warning(
                "GEMINI_API_KEY is not configured in environment or backend/.env. "
                "Gemini client initialization skipped."
            )
            return None

        try:
            # Initialize official Google GenAI Client
            # NEVER log or print the raw key value
            self._client = genai.Client(api_key=settings.GEMINI_API_KEY)
            logger.info("Successfully initialized Google GenAI client.")
            return self._client
        except Exception as e:
            logger.error(f"Failed to initialize Google GenAI client: {type(e).__name__}")
            self._client = None
            return None

    def check_status(self) -> Dict[str, Any]:
        """Check client configuration and readiness without sending document data or exposing secrets."""
        settings = get_settings()
        is_configured = settings.is_gemini_configured

        client = self.get_client() if is_configured else None

        if not is_configured:
            return {
                "configured": False,
                "status": "missing_key",
                "message": "GEMINI_API_KEY is not set or using default placeholder.",
                "target_model": self.DEFAULT_MODEL,
            }

        if client is None:
            return {
                "configured": True,
                "status": "initialization_failed",
                "message": "GEMINI_API_KEY is present but GenAI Client initialization failed.",
                "target_model": self.DEFAULT_MODEL,
            }

        return {
            "configured": True,
            "status": "ready",
            "message": "Google GenAI client initialized and ready.",
            "target_model": self.DEFAULT_MODEL,
        }

    def reset(self) -> None:
        """Reset internal client instance (useful for testing configuration changes)."""
        self._client = None


gemini_client_manager = GeminiClientManager()


def get_gemini_client() -> Optional[genai.Client]:
    """Dependency helper to get the active Google GenAI client."""
    return gemini_client_manager.get_client()
