"""Manual live connectivity check for the configured Gemini model."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai


def main() -> None:
    """Make one live Gemini request when this script is run directly."""
    load_dotenv(Path(__file__).with_name(".env"))

    api_key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL")
    if not api_key or not model:
        raise SystemExit(
            "Set GEMINI_API_KEY and GEMINI_MODEL in backend/.env before running this test."
        )

    with genai.Client(api_key=api_key) as client:
        response = client.models.generate_content(
            model=model,
            contents="What is the capital of Australia?",
        )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    print(response.text)


if __name__ == "__main__":
    main()
