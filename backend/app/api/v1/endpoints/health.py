"""System health and diagnostic endpoints."""

from datetime import datetime, timezone
import os
from typing import Any, Dict
from fastapi import APIRouter
from app.core.config import get_settings
from app.core.database import db_manager
from app.core.gemini_client import gemini_client_manager

router = APIRouter()


@router.get("/health", summary="System Health & Diagnostic Status")
def get_system_health() -> Dict[str, Any]:
    """Inspect and report the health of all backing services and components.

    Checks:
    - MongoDB connection status
    - Gemini API key configuration (presence only, no secrets exposed)
    - Tesseract OCR binary path and presence
    - Poppler rendering utility status
    """
    settings = get_settings()
    mongo_health = db_manager.check_health()
    gemini_health = gemini_client_manager.check_status()

    # Determine overall system readiness
    is_mongo_ok = mongo_health.get("status") == "connected"
    is_gemini_ok = gemini_health.get("status") == "ready"
    is_tesseract_ok = settings.is_tesseract_available

    # Degraded if database is unreachable or core LLM key is missing
    overall_status = "ok" if (is_mongo_ok and is_gemini_ok) else "degraded"

    return {
        "status": overall_status,
        "app_name": settings.PROJECT_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {
            "mongodb": mongo_health,
            "gemini_api": gemini_health,
            "tesseract_ocr": {
                "available": is_tesseract_ok,
                "configured_path": settings.TESSERACT_CMD,
                "exists_on_disk": os.path.exists(settings.TESSERACT_CMD),
            },
            "poppler": {
                "configured": bool(settings.POPPLER_PATH),
                "available": settings.is_poppler_configured,
                "configured_path": settings.POPPLER_PATH or None,
            },
        },
    }
