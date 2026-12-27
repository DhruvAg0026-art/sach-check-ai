"""Thread-safe total budget for provider search calls."""

from __future__ import annotations

import threading


class SearchCallBudget:
    """Reserve one slot immediately before each external search request."""

    def __init__(self, max_calls: int) -> None:
        if (
            not isinstance(max_calls, int)
            or isinstance(max_calls, bool)
            or max_calls < 0
        ):
            raise ValueError("max_calls must be a non-negative integer.")
        self.max_calls = max_calls
        self._calls_used = 0
        self._lock = threading.Lock()

    @property
    def calls_used(self) -> int:
        with self._lock:
            return self._calls_used

    @property
    def remaining(self) -> int:
        with self._lock:
            return self.max_calls - self._calls_used

    def reserve(self) -> bool:
        with self._lock:
            if self._calls_used >= self.max_calls:
                return False
            self._calls_used += 1
            return True
