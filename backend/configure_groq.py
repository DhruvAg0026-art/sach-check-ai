"""Configure local Groq-only LLM roles; never print the API key."""
from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path

import httpx
from dotenv import dotenv_values, set_key

ENV_PATH = Path(__file__).resolve().parent / ".env"
MODELS_URL = "https://api.groq.com/openai/v1/models"


def list_models(key: str) -> list[str]:
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        response = client.get(MODELS_URL, headers={"Authorization": f"Bearer {key}"})
    if response.status_code != 200:
        raise ValueError(f"Groq model discovery failed (HTTP {response.status_code}).")
    rows = response.json()["data"]
    return sorted({row["id"] for row in rows if isinstance(row.get("id"), str)
                   and row.get("active", True) is not False})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Exact chat-capable model ID returned by Groq.")
    parser.add_argument("--list", action="store_true", help="List account models without writing .env.")
    args = parser.parse_args()
    if not args.list and not args.model:
        parser.error("Specify --list or --model MODEL_ID.")
    existing = dotenv_values(ENV_PATH)
    key = (os.environ.get("GROQ_API_KEY") or existing.get("GROQ_API_KEY") or "").strip()
    if not key or key.startswith("your_"):
        key = getpass.getpass("Groq API key (hidden): ").strip()
    if not key:
        parser.error("Groq API key required.")
    try:
        models = list_models(key)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        print("Groq model discovery failed; check your API key, network and account.")
        return 1
    if args.list:
        print("Available Groq model IDs (choose a chat model supporting JSON mode):")
        print("\n".join(models))
        return 0
    model = args.model.strip()
    if model not in models:
        print("Requested model is not listed for this account. Run --list first.")
        return 1
    values = {"LLM_PROVIDER": "groq", "GROQ_API_KEY": key, "GROQ_MODEL": model,
              "TARGET_PROVIDER": "groq", "TARGET_MODEL": model,
              "CLAIM_EXTRACTION_MODEL": model, "VERIFIER_PROVIDER": "groq",
              "VERIFIER_MODEL": model, "REPAIR_PROVIDER": "groq", "REPAIR_MODEL": model,
              "TARGET_GROQ_API_KEY": "", "VERIFIER_GROQ_API_KEY": ""}
    # Existing shell variables take precedence over .env in the backend.
    if any(k in os.environ and os.environ[k] != v for k, v in values.items()):
        print("Conflicting shell variables exist; remove old provider/model overrides and try again.")
        return 1
    ENV_PATH.touch(exist_ok=True)
    for name, value in values.items():
        set_key(str(ENV_PATH), name, value)
    print(f"Updated local .env: all LLM roles use Groq / {model}.")
    print("Existing unrelated settings preserved. No chat generation calls were made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
