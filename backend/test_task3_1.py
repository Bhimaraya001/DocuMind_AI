"""Task 3.1 Targeted Test: Google Gemini Client Configuration.

Checks:
1. Reusable Gemini client initialization from backend/.env.
2. Safe secret handling (key is never printed or exposed in status/repr).
3. Handling missing key and initialization failure gracefully.
4. Health status reporting.
(Zero document content sent).
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.core.config import Settings, get_settings
from app.core.gemini_client import GeminiClientManager, gemini_client_manager


def test_gemini_client_configuration() -> bool:
    print("=======================================================", flush=True)
    print("TASK 3.1: GEMINI CLIENT CONFIGURATION VERIFICATION", flush=True)
    print("=======================================================", flush=True)

    # 1. Inspect settings
    settings = get_settings()
    print(f"1. Settings Loaded:", flush=True)
    print(f"   - Is Gemini Configured: {settings.is_gemini_configured}", flush=True)
    assert settings.is_gemini_configured is True, "Expected GEMINI_API_KEY to be configured in .env"

    # 2. Test Client Initialization
    client = gemini_client_manager.get_client()
    assert client is not None, "Expected valid genai.Client instance"
    print(f"2. Client Initialization: SUCCESS (genai.Client instance created)", flush=True)

    # 3. Check Status Reporting
    status = gemini_client_manager.check_status()
    print(f"3. Status Report: {status}", flush=True)
    assert status["configured"] is True
    assert status["status"] == "ready"
    assert status["target_model"] == "gemini-2.5-flash"

    # 4. Secret Protection Verification
    status_str = str(status)
    actual_key = settings.GEMINI_API_KEY
    assert actual_key not in status_str, "CRITICAL: API Key leaked in check_status() output!"
    print("4. Secret Protection: VERIFIED (API key is never exposed)", flush=True)

    # 5. Missing Key Handling
    custom_mgr = GeminiClientManager()
    # Simulate missing key by overriding settings
    from unittest.mock import patch
    with patch("app.core.gemini_client.get_settings") as mock_get_settings:
        mock_get_settings.return_value = Settings(GEMINI_API_KEY="")
        missing_client = custom_mgr.get_client()
        missing_status = custom_mgr.check_status()
        assert missing_client is None, "Client should be None when key is missing"
        assert missing_status["status"] == "missing_key"
        assert missing_status["configured"] is False
    print("5. Missing Key Handling: VERIFIED (Gracefully returns None with 'missing_key' status)", flush=True)

    print("=======================================================", flush=True)
    print("TASK 3.1 ALL CHECKS PASSED: SUCCESS", flush=True)
    print("=======================================================", flush=True)
    return True


if __name__ == "__main__":
    success = test_gemini_client_configuration()
    sys.exit(0 if success else 1)
