"""
Task 3.4 — Gemini Model Availability & Generation Verification Script.

Purpose  : List models available to the configured API key, filter for
           content-generation support, and probe each with a minimal
           generation request (one sentence, no document content).

Security : API key is read from .env via pydantic-settings.
           It is never printed, logged, or included in output strings.
"""

import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.core.config import get_settings
from google import genai
from google.genai import types
from google.genai.errors import APIError

PROBE_PROMPT = "Reply with exactly one sentence confirming you can generate text."
GENERATION_METHOD = "generateContent"  # method models must support


def masked_key(key: str) -> str:
    """Return a safely masked version for display — never the full value."""
    if not key or len(key) < 8:
        return "***"
    return key[:4] + "***" + key[-3:]


def main() -> None:
    settings = get_settings()

    if not settings.is_gemini_configured:
        print("ERROR: GEMINI_API_KEY is not configured. Cannot proceed.")
        sys.exit(1)

    api_key = settings.GEMINI_API_KEY
    print(f"[INFO] API key present: {masked_key(api_key)}")
    print(f"[INFO] Initializing Google GenAI client...")

    client = genai.Client(api_key=api_key)
    print("[INFO] Client initialized.\n")

    # ── 1. List all models ────────────────────────────────────────────────
    print("=" * 60)
    print("STEP 1: Fetching available models for this API key")
    print("=" * 60)

    all_models = []
    try:
        for m in client.models.list():
            all_models.append(m)
    except Exception as exc:
        print(f"[ERROR] Could not list models: {type(exc).__name__}: {exc}")
        sys.exit(1)

    print(f"[INFO] Total models returned: {len(all_models)}\n")

    # ── 2. Filter for generateContent support ────────────────────────────
    generative_models = []
    for m in all_models:
        # supported_actions is a list of strings on the Model object
        actions = getattr(m, "supported_actions", None) or []
        # Some SDK versions expose it as supported_generation_methods
        if not actions:
            actions = getattr(m, "supported_generation_methods", None) or []
        if GENERATION_METHOD in actions or not actions:
            # If actions list is empty we still probe it — better than skipping
            generative_models.append(m)

    print("=" * 60)
    print("STEP 2: Models supporting content generation")
    print("=" * 60)
    for m in generative_models:
        display_name = getattr(m, "display_name", "") or ""
        actions = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
        print(f"  • {m.name:<45}  display='{display_name}'  actions={actions}")

    print()

    # ── 3. Probe each generative model ───────────────────────────────────
    print("=" * 60)
    print("STEP 3: Minimal generation probe per model")
    print("=" * 60)

    results = []
    for m in generative_models:
        model_name = m.name  # e.g. "models/gemini-3.8-flash"
        print(f"\n  → Probing: {model_name}")
        t0 = time.time()
        status = None
        answer_snippet = ""
        error_detail = ""

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=PROBE_PROMPT,
                config=types.GenerateContentConfig(temperature=0.1),
            )
            elapsed = round(time.time() - t0, 2)
            if response and response.text:
                status = "OK"
                answer_snippet = response.text.strip()[:120]
                print(f"     Status  : OK ({elapsed}s)")
                print(f"     Response: {answer_snippet}")
            else:
                status = "EMPTY_RESPONSE"
                print(f"     Status  : EMPTY_RESPONSE ({elapsed}s)")

        except APIError as api_err:
            elapsed = round(time.time() - t0, 2)
            status = f"HTTP_{api_err.code}"
            error_detail = str(api_err)
            print(f"     Status  : {status} ({elapsed}s)")
            print(f"     Detail  : {error_detail[:200]}")

        except Exception as exc:
            elapsed = round(time.time() - t0, 2)
            status = type(exc).__name__
            error_detail = str(exc)[:200]
            print(f"     Status  : {status} ({elapsed}s)")
            print(f"     Detail  : {error_detail}")

        results.append({
            "model": model_name,
            "status": status,
            "snippet": answer_snippet,
            "error": error_detail,
        })

    # ── 4. Summary table ─────────────────────────────────────────────────
    print()
    print("=" * 60)
    print("STEP 4: Summary")
    print("=" * 60)
    print(f"{'Model':<45} {'Status'}")
    print("-" * 60)
    for r in results:
        print(f"{r['model']:<45} {r['status']}")

    working = [r for r in results if r["status"] == "OK"]
    print()
    if working:
        print(f"[RESULT] {len(working)} model(s) responded successfully:")
        for r in working:
            print(f"  ✅  {r['model']}")
        recommended = working[0]["model"]
        print(f"\n[RECOMMENDATION] Use: {recommended}")
    else:
        print("[RESULT] No model returned a successful generation response.")
        print("         All errors are listed above.")

    print("=" * 60)


if __name__ == "__main__":
    main()
