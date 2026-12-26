import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from tavily import TavilyClient


def main() -> None:
    """Make one live Tavily request when this script is run directly."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

    load_dotenv(Path(__file__).with_name(".env"))

    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set TAVILY_API_KEY in backend/.env before running this test."
        )

    client = TavilyClient(api_key=api_key)
    response = client.search(
        query="Capital of Australia",
        max_results=3,
    )

    for result in response["results"]:
        print(result["title"])
        print(result["url"])
        print(result["content"])
        print("-" * 50)


if __name__ == "__main__":
    main()
