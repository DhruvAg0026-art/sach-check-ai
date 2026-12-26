"""Console helpers that safely render multilingual text on Windows terminals."""

from __future__ import annotations

import sys
from typing import TextIO


def configure_console_streams() -> None:
    """Prefer UTF-8 while retaining a safe fallback for redirected streams."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="backslashreplace")
        except (OSError, ValueError):
            continue


def write_console(text: str, stream: TextIO | None = None) -> None:
    """Write text directly when encodable, otherwise use escaped Unicode."""
    target = stream or sys.stdout
    encoding = getattr(target, "encoding", None) or "ascii"
    try:
        text.encode(encoding)
        rendered = text
    except LookupError:
        rendered = text.encode("ascii", errors="backslashreplace").decode("ascii")
    except UnicodeEncodeError:
        rendered = text.encode(encoding, errors="backslashreplace").decode(
            encoding,
            errors="replace",
        )
    try:
        target.write(rendered)
    except UnicodeEncodeError:
        escaped = text.encode("ascii", errors="backslashreplace").decode("ascii")
        target.write(escaped)
    target.flush()
