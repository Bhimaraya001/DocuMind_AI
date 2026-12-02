"""Phase 0 Verification Test Script for DocuMind AI.

Validates:
1. Environment & configuration loading (.env)
2. Secret masking and credentials protection
3. MongoDB client lifecycle & safe health check
4. FastAPI application initialization, OpenAPI schema, and endpoint handlers
"""

import os
import sys
import time

# Ensure backend directory is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.api.v1.endpoints.health import get_system_health
from app.core.config import Settings, get_settings
from app.core.database import db_manager
from app.main import app, root_endpoint


def test_configuration_loading() -> None:
    start = time.time()
    print("[1/4] Testing Configuration & Environment Loading...", flush=True)
    settings = get_settings()

    print(f"      - Project Name: {settings.PROJECT_NAME}", flush=True)
    print(f"      - API Prefix: {settings.API_V1_PREFIX}", flush=True)
    print(f"      - Database Name: {settings.DATABASE_NAME}", flush=True)
    print(f"      - Masked MongoDB URI: {settings.masked_mongodb_uri}", flush=True)
    print(f"      - Gemini Configured: {settings.is_gemini_configured}", flush=True)
    print(f"      - Tesseract Exists on Disk: {settings.is_tesseract_available}", flush=True)
    print(f"      - Poppler Configured: {settings.is_poppler_configured}", flush=True)

    # Secret Masking Test
    dummy_settings = Settings(
        MONGODB_URI="mongodb+srv://admin_user:superSecretPassword123@cluster0.abcde.mongodb.net/testdb",
        GEMINI_API_KEY="AIzaSyDummySecretKeyForTestOnly12345678",
    )
    assert "superSecretPassword123" not in dummy_settings.masked_mongodb_uri, "Password leaked in masked URI!"
    assert "***:***@" in dummy_settings.masked_mongodb_uri, "Masking pattern failed!"
    print(f"      -> Config & Secret Masking: PASSED ({time.time() - start:.2f}s)", flush=True)


def test_database_manager() -> None:
    start = time.time()
    print("[2/4] Testing MongoDB Lifecycle & Health Reporting...", flush=True)
    # Perform non-blocking lifecycle test
    db_manager.connect()
    health = db_manager.check_health()
    print(f"      - Connection Status: {health.get('status')}", flush=True)
    print(f"      - Database: {health.get('database_name')}", flush=True)
    assert "password" not in str(health).lower(), "Sensitive credential found in health output!"
    db_manager.close()
    print(f"      -> Database Manager: PASSED ({time.time() - start:.2f}s)", flush=True)


def test_fastapi_endpoints_and_openapi() -> None:
    start = time.time()
    print("[3/4] Testing FastAPI App, OpenAPI Schema & Route Handlers...", flush=True)

    # 1. Verify OpenAPI schema compilation
    openapi_schema = app.openapi()
    assert openapi_schema["info"]["title"] == "DocuMind AI"
    assert "/api/v1/health" in openapi_schema["paths"]
    print("      - OpenAPI Schema compiled successfully with /api/v1/health route", flush=True)

    # 2. Test Root Endpoint Handler
    root_data = root_endpoint()
    assert root_data["status"] == "online"
    assert root_data["name"] == "DocuMind AI"
    print(f"      - Root Handler -> status: '{root_data['status']}'", flush=True)

    # 3. Test Health Endpoint Handler
    health_data = get_system_health()
    assert "services" in health_data
    assert "mongodb" in health_data["services"]
    assert "gemini_api" in health_data["services"]
    assert "tesseract_ocr" in health_data["services"]
    assert health_data["services"]["tesseract_ocr"]["available"] is True
    print(f"      - Health Handler -> status: '{health_data['status']}'", flush=True)

    # 4. Secret Leakage Verification
    health_repr = str(health_data)
    assert "password" not in health_repr.lower(), "Password keyword in response!"
    assert "AIzaSy" not in health_repr, "Gemini key pattern in response!"
    print(f"      -> FastAPI Endpoints & Health Check: PASSED ({time.time() - start:.2f}s)", flush=True)


if __name__ == "__main__":
    overall_start = time.time()
    print("===================================================", flush=True)
    print("DOCUMIND AI - PHASE 0 VERIFICATION SUITE", flush=True)
    print("===================================================", flush=True)
    try:
        test_configuration_loading()
        test_database_manager()
        test_fastapi_endpoints_and_openapi()
        print("===================================================", flush=True)
        print(f"[4/4] ALL PHASE 0 VERIFICATIONS PASSED IN {time.time() - overall_start:.2f}s", flush=True)
        print("===================================================", flush=True)
    except AssertionError as ae:
        print(f"\n[FAIL] Assertion Error: {ae}", flush=True)
        sys.exit(1)
    except Exception as e:
        print(f"\n[FAIL] Unexpected Exception: {e}", flush=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)
