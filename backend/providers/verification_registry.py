"""Explicit provider registry for Module 6 verification."""

from __future__ import annotations

from typing import Any

from core.config import Settings
from core.llm_client import LLMClient, RequestAttemptBudget, create_structured_client
from core.verification_config import VerificationSettings
from providers.verification_provider import (
    GeminiVerificationProvider,
    MockVerificationProvider,
    VerificationProvider,
)


def create_verification_provider(
    settings: VerificationSettings,
    *,
    attempt_budget: RequestAttemptBudget,
    client: Any | None = None,
) -> VerificationProvider:
    if settings.provider == "mock":
        return MockVerificationProvider()
    if settings.provider == "groq":
        config = Settings("", "", provider="groq", groq_api_key=settings.groq_api_key,
                          groq_model=settings.model, request_timeout_seconds=settings.request_timeout_seconds,
                          total_timeout_seconds=settings.total_timeout_seconds)
        llm_client = create_structured_client(config, attempt_budget=attempt_budget,
                                               max_total_attempts=settings.max_attempts_per_claim)
        return GeminiVerificationProvider(llm_client, requested_model_id=settings.model)
    if settings.provider == "gemini":
        gemini_settings = Settings(
            gemini_api_key=settings.gemini_api_key,
            gemini_model=settings.model,
            gemini_fallback_model=None,
            request_timeout_seconds=settings.request_timeout_seconds,
            total_timeout_seconds=settings.total_timeout_seconds,
        )
        llm_client = LLMClient(
            gemini_settings,
            client=client,
            max_total_attempts=settings.max_attempts_per_claim,
            max_primary_attempts=1,
            base_delay_seconds=0,
            max_delay_seconds=0,
            attempt_budget=attempt_budget,
        )
        return GeminiVerificationProvider(
            llm_client,
            requested_model_id=settings.model,
        )
    raise ValueError(f"Unknown verification provider: {settings.provider}")
