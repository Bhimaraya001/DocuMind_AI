"""Google Gemini answer generation service for DocuMind AI RAG."""

from dataclasses import dataclass
import logging
import re
from typing import Generator, Optional, Union
from google.genai import types
from google.genai.errors import APIError
from app.core.config import get_settings
from app.core.gemini_client import GeminiClientManager, gemini_client_manager
from app.services.context_builder import StructuredContext
from app.services.prompt_templates import RAGPrompt, build_rag_prompt

logger = logging.getLogger("documind.gemini")


@dataclass
class GenerationResult:
    """Structured response from the Gemini generation service."""

    answer: str
    model_used: str
    success: bool
    error_type: Optional[str] = None
    error_message: Optional[str] = None


class GeminiAnswerService:
    """Service that accepts question + context and coordinates Gemini generation with robust error handling."""

    DEFAULT_MODEL = GeminiClientManager.DEFAULT_MODEL

    def __init__(self, default_model: Optional[str] = None) -> None:
        self.settings = get_settings()
        self.default_model = default_model or self.DEFAULT_MODEL

    def _sanitize_error_message(self, message: str) -> str:
        """Strip any accidental API keys or authorization tokens from error strings."""
        if not message:
            return ""
        # Remove Google API key patterns (AIzaSy...) and Interactions API tokens (AQ....)
        cleaned = re.sub(r"AIzaSy[0-9A-Za-z-_]{33}", "AIzaSy***", message)
        cleaned = re.sub(r"AQ\.[0-9A-Za-z._-]{10,}", "AQ.***", cleaned)
        # Remove any key=... parameters in URLs
        cleaned = re.sub(r"(key=)[^&\s]+", r"\1***", cleaned)
        return cleaned

    def generate_rag_answer(
        self,
        question: str,
        context: Union[str, StructuredContext],
        model: Optional[str] = None,
    ) -> GenerationResult:
        """Generate a grounded answer using the configured Gemini model.

        Args:
            question: User's question.
            context: Retrieved document context string or StructuredContext.
            model: Optional model override (defaults to GeminiClientManager.DEFAULT_MODEL).

        Returns:
            GenerationResult dataclass.
        """
        target_model = model or self.default_model
        client = gemini_client_manager.get_client()

        if client is None:
            logger.warning("Gemini client is unconfigured. Cannot generate answer.")
            return GenerationResult(
                answer="",
                model_used=target_model,
                success=False,
                error_type="ClientNotConfigured",
                error_message="Gemini client is not configured or GEMINI_API_KEY is missing.",
            )

        rag_prompt: RAGPrompt = build_rag_prompt(question=question, context=context)

        logger.info(f"Submitting RAG query to Gemini model: '{target_model}'")
        try:
            config = types.GenerateContentConfig(
                system_instruction=rag_prompt.system_instruction,
                temperature=0.2,
            )

            response = client.models.generate_content(
                model=target_model,
                contents=rag_prompt.user_prompt,
                config=config,
            )

            if response and response.text:
                generated_text = response.text.strip()
                logger.info(
                    f"Successfully generated answer using '{target_model}' ({len(generated_text)} chars)"
                )
                return GenerationResult(
                    answer=generated_text,
                    model_used=target_model,
                    success=True,
                )

            return GenerationResult(
                answer="",
                model_used=target_model,
                success=False,
                error_type="EmptyResponse",
                error_message=f"Model '{target_model}' returned empty text.",
            )

        except APIError as api_err:
            clean_msg = self._sanitize_error_message(str(api_err))
            error_type = f"APIError_{api_err.code or 'Unknown'}"
            logger.warning(f"Gemini APIError on '{target_model}' ({api_err.code}): {clean_msg}")
            return GenerationResult(
                answer="",
                model_used=target_model,
                success=False,
                error_type=error_type,
                error_message=clean_msg or "Gemini API request failed.",
            )
        except Exception as exc:
            clean_msg = self._sanitize_error_message(str(exc))
            error_type = type(exc).__name__
            logger.warning(f"Gemini unexpected error on '{target_model}': {clean_msg}")
            return GenerationResult(
                answer="",
                model_used=target_model,
                success=False,
                error_type=error_type,
                error_message=clean_msg or "Failed to generate answer.",
            )


gemini_service = GeminiAnswerService()
