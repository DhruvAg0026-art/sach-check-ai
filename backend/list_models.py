"""List configured-account Gemini models that support generateContent."""

from __future__ import annotations

import sys

from google import genai
from google.genai import errors, types
from httpx import ConnectError as HTTPXConnectError
from httpx import TimeoutException as HTTPXTimeoutException
from httpx2 import ConnectError as HTTPX2ConnectError
from httpx2 import TimeoutException as HTTPX2TimeoutException

from core.config import ConfigurationError, Settings


def _normalized_model_id(model_id: str) -> str:
    """Normalize the common models/ prefix for primary-model comparisons."""
    return model_id.removeprefix("models/")


def main() -> int:
    """List only models returned by the configured API key with generation support."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    try:
        settings = Settings.from_env()
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    if settings.provider == "groq":
        from configure_groq import list_models
        try:
            model_ids = list_models(settings.groq_api_key)
        except Exception:
            print("Groq model discovery failed; check your account or network.", file=sys.stderr)
            return 1
        print("Groq account models:")
        print("\n".join(model_ids))
        print(f"Configured primary model {settings.groq_model!r}: "
              + ("available" if settings.groq_model in model_ids else "not listed"))
        return 0

    try:
        with genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(
                timeout=int(settings.request_timeout_seconds * 1000),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        ) as client:
            model_ids = sorted(
                model.name
                for model in client.models.list()
                if model.name
                and "generateContent" in (model.supported_actions or [])
            )
    except errors.APIError as exc:
        detail = (exc.message or "No additional details.").replace(
            settings.gemini_api_key,
            "[REDACTED]",
        )
        detail = " ".join(detail.split())[:500]
        print(
            f"Model discovery failed with status {exc.code}: {detail}",
            file=sys.stderr,
        )
        return 1
    except (
        HTTPXConnectError,
        HTTPXTimeoutException,
        HTTPX2ConnectError,
        HTTPX2TimeoutException,
    ):
        print("Model discovery failed due to a network error.", file=sys.stderr)
        return 1

    if not model_ids:
        print("No generateContent-capable models were returned.", file=sys.stderr)
        return 1

    print("Models available for generateContent:")
    for model_id in model_ids:
        print(model_id)

    primary_is_available = any(
        model_id == settings.gemini_model
        or _normalized_model_id(model_id)
        == _normalized_model_id(settings.gemini_model)
        for model_id in model_ids
    )
    print(
        f"Configured primary model {settings.gemini_model!r}: "
        + ("available" if primary_is_available else "not listed")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
