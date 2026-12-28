"""One sequential, checkpointed ledger for every external arena request."""
import time
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt

from core.llm_client import RequestAttemptBudget
from core.search_budget import SearchCallBudget

Stage = Literal["generation", "semantic", "target", "extraction", "verification", "search", "repair"]


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    max_rounds: int = Field(default=1, ge=1, le=100)
    max_candidates_per_round: int = Field(default=1, ge=1, le=20)
    max_claims_per_response: int | None = Field(default=None, ge=1)
    max_gemini_attempts: NonNegativeInt = 0
    max_search_attempts: NonNegativeInt = 0
    max_seconds: float = Field(default=120, gt=0)
    stage_limits: dict[Stage, NonNegativeInt] = Field(default_factory=dict)


class Usage(BaseModel):
    attempts: dict[Stage, NonNegativeInt] = Field(default_factory=dict)
    elapsed_seconds: float = Field(default=0, ge=0, allow_inf_nan=False)

    @property
    def gemini(self):
        return sum(self.attempts.values()) - self.attempts.get("search", 0)


class StopArena(Exception):
    pass


class Ledger:
    """All stage views reserve from the same cumulative limits, including on resume."""

    def __init__(self, limits: Limits, usage: Usage, checkpoint: Callable,
                 cancelled=lambda: False, clock=time.monotonic):
        self.limits, self.usage = limits, usage
        self.clock, self.cancelled, self.checkpoint = clock, cancelled, checkpoint
        self.started = clock() - usage.elapsed_seconds
        self.on_stage = None
        self.stop_on_provider_error = False

    def stage(self, name):
        if self.on_stage:
            self.check()
            self.on_stage(name)

    def tick(self):
        self.usage.elapsed_seconds = self.clock() - self.started

    def check(self):
        self.tick()
        if self.cancelled():
            raise StopArena("cancelled")
        if self.usage.elapsed_seconds >= self.limits.max_seconds:
            raise StopArena("time_limit")

    def remaining(self, stage):
        used = self.usage.attempts.get(stage, 0)
        available = (self.limits.max_search_attempts - used if stage == "search"
                     else self.limits.max_gemini_attempts - self.usage.gemini)
        return max(0, min(available, self.limits.stage_limits.get(stage, used + available) - used))

    def timeout(self, configured):
        self.check()
        remaining = self.limits.max_seconds - self.usage.elapsed_seconds
        if remaining < 0.01:
            raise StopArena("time_limit")
        return min(configured, remaining)

    def require(self, stage):
        self.check()
        if not self.remaining(stage):
            raise StopArena(stage + "_budget_exhausted")

    def charge(self, stage):
        self.require(stage)
        self.usage.attempts[stage] = self.usage.attempts.get(stage, 0) + 1
        self.checkpoint()
        if self.on_stage:
            # Cancellation may have arrived during the atomic reservation.
            try:
                self.check()
            except StopArena:
                self.usage.attempts[stage] -= 1
                self.checkpoint()
                raise

    def requests(self, stage, cap=1):
        self.require(stage)
        ledger = self

        class Requests(RequestAttemptBudget):
            def consume(self):
                if not self.remaining:
                    return False
                ledger.charge(stage)
                return super().consume()

        return Requests(min(cap, self.remaining(stage)))

    def searches(self):
        self.require("search")
        ledger = self

        class Searches(SearchCallBudget):
            def reserve(self):
                if not self.remaining:
                    return False
                ledger.charge("search")
                return super().reserve()

        return Searches(self.remaining("search"))
