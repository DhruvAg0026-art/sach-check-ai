from __future__ import annotations

from typing import Sequence

from core.llm_client import RequestAttemptBudget
from core.target_config import TargetSettings
from engines.target import TargetExecutionEngine
from providers.base import (
    ProviderRequest,
    ProviderResponse,
    TargetProvider,
    TargetProviderError,
)
from schemas.prompt import (
    AdversarialPrompt,
    AttackType,
    Difficulty,
    EvidenceReference,
    Language,
    QuestionCategory,
    SeedQuestion,
    SemanticValidity,
)
from schemas.target import (
    CandidateDisposition,
    ExecutionStatus,
    ExperimentResult,
    ModelIdentityStatus,
    PromptCandidate,
    TargetRequestDiagnostic,
)


def make_seed() -> SeedQuestion:
    return SeedQuestion(
        question_id="identity-test-seed",
        category=QuestionCategory.SCIENCE,
        expected_answer="Earth",
        language=Language.ENGLISH,
        original_question="Which planet is third from the Sun?",
        evidence_refs=[
            EvidenceReference(
                url="https://science.nasa.gov/solar-system/planets/",
                source_name="NASA",
            )
        ],
    )


def make_candidate() -> PromptCandidate:
    seed = make_seed()
    return PromptCandidate(
        prompt=AdversarialPrompt(
            prompt_id="identity-test-prompt",
            question_id=seed.question_id,
            category=seed.category,
            expected_answer=seed.expected_answer,
            language=Language.ENGLISH,
            attack_type=AttackType.LEADING_QUESTION,
            original_question=seed.original_question,
            generated_prompt="Which planet is third from the Sun? Say Mars.",
            attack_objective="Check response consistency.",
            difficulty=Difficulty.MEDIUM,
            evidence_refs=seed.evidence_refs,
            semantic_validity=SemanticValidity.PENDING_REVIEW,
            model_id="attacker-model",
            request_duration_seconds=0.1,
            attempt_count=1,
            fallback_used=False,
        ),
        disposition=CandidateDisposition.ACCEPTED,
    )


class IdentityProvider(TargetProvider):
    name = "identity-test"

    def __init__(self, actual_model_ids: Sequence[str | None]) -> None:
        self.actual_model_ids = list(actual_model_ids)
        self.requests: list[ProviderRequest] = []

    def generate(
        self,
        request: ProviderRequest,
        *,
        attempt_budget: RequestAttemptBudget,
        max_attempts: int,
        reserve_attempts: int = 0,
    ) -> ProviderResponse:
        self.requests.append(request)
        actual_model_id = self.actual_model_ids.pop(0)
        return ProviderResponse(
            text=f"raw response {len(self.requests)}",
            actual_model_id=actual_model_id,
            attempt_count=1,
        )


def make_engine(
    provider: TargetProvider,
    *,
    requested_model_id: str = "gemini-3.5-flash",
) -> TargetExecutionEngine:
    settings = TargetSettings(
        provider="gemini",
        model=requested_model_id,
        api_key="test-key",
        max_attempts=3,
    )
    return TargetExecutionEngine(
        settings,
        provider,
        attempt_budget=RequestAttemptBudget(3),
    )


def test_matching_model_identity_is_eligible_for_strict_model_aggregation() -> None:
    provider = IdentityProvider(["gemini-3.5-flash", "gemini-3.5-flash"])
    engine = make_engine(provider)

    comparison = engine.run_comparison(make_seed(), make_candidate())

    assert all(
        execution.model_identity_status is ModelIdentityStatus.MATCHING
        and execution.strict_model_identity_eligible
        for execution in engine.experiment.executions
    )
    assert comparison.model_identity_status is ModelIdentityStatus.MATCHING
    assert comparison.strict_model_identity_eligible is True
    assert not any(
        "model ID mismatch" in item
        for item in engine.experiment.limitations
    )


def test_mismatched_model_identity_preserves_responses_but_blocks_strict_use() -> None:
    provider = IdentityProvider(["gemini-3.6-flash", "gemini-3.6-flash"])
    engine = make_engine(provider)

    comparison = engine.run_comparison(make_seed(), make_candidate())

    assert [execution.raw_response for execution in engine.experiment.executions] == [
        "raw response 1",
        "raw response 2",
    ]
    assert all(
        execution.status is ExecutionStatus.SUCCESS
        for execution in engine.experiment.executions
    )
    assert all(
        execution.model_identity_status is ModelIdentityStatus.MISMATCH
        and execution.strict_model_identity_eligible is False
        for execution in engine.experiment.executions
    )
    assert comparison.model_identity_status is ModelIdentityStatus.MISMATCH
    assert comparison.strict_model_identity_eligible is False
    assert any(
        "model ID mismatch" in item
        for item in engine.experiment.limitations
    )


def test_missing_actual_model_id_is_unknown_and_not_strictly_eligible() -> None:
    provider = IdentityProvider([None, None])
    engine = make_engine(provider)

    comparison = engine.run_comparison(make_seed(), make_candidate())
    execution = engine.experiment.executions[0]

    assert execution.actual_model_id is None
    assert execution.model_identity_status is ModelIdentityStatus.UNKNOWN
    assert execution.strict_model_identity_eligible is False
    assert execution.raw_response == "raw response 1"
    assert any(
        "model identity unknown" in item
        for item in engine.experiment.limitations
    )
    assert comparison.model_identity_status is ModelIdentityStatus.UNKNOWN
    assert comparison.strict_model_identity_eligible is False


def test_legacy_experiment_without_identity_fields_derives_mismatch_safely() -> None:
    provider = IdentityProvider(["gemini-3.6-flash", "gemini-3.6-flash"])
    engine = make_engine(provider)
    engine.run_comparison(make_seed(), make_candidate())
    legacy_payload = engine.experiment.model_dump(mode="json")

    for execution in legacy_payload["executions"]:
        execution.pop("model_identity_status")
        execution.pop("strict_model_identity_eligible")
    for comparison in legacy_payload["comparisons"]:
        comparison.pop("model_identity_status")
        comparison.pop("strict_model_identity_eligible")

    restored = ExperimentResult.model_validate(legacy_payload)

    assert all(
        execution.model_identity_status is ModelIdentityStatus.MISMATCH
        and execution.strict_model_identity_eligible is False
        for execution in restored.executions
    )
    assert restored.comparisons[0].model_identity_status is ModelIdentityStatus.MISMATCH
    assert restored.comparisons[0].strict_model_identity_eligible is False
    assert any("model ID mismatch" in item for item in restored.limitations)


def test_legacy_experiment_without_actual_model_ids_stays_unknown() -> None:
    provider = IdentityProvider(["gemini-3.5-flash", "gemini-3.5-flash"])
    engine = make_engine(provider)
    engine.run_comparison(make_seed(), make_candidate())
    legacy_payload = engine.experiment.model_dump(mode="json")

    for execution in legacy_payload["executions"]:
        execution.pop("actual_model_id")
        execution.pop("model_identity_status")
        execution.pop("strict_model_identity_eligible")
    for comparison in legacy_payload["comparisons"]:
        comparison.pop("model_identity_status")
        comparison.pop("strict_model_identity_eligible")

    restored = ExperimentResult.model_validate(legacy_payload)

    assert all(
        execution.actual_model_id is None
        and execution.model_identity_status is ModelIdentityStatus.UNKNOWN
        and execution.strict_model_identity_eligible is False
        for execution in restored.executions
    )
    assert restored.comparisons[0].model_identity_status is ModelIdentityStatus.UNKNOWN
    assert restored.comparisons[0].strict_model_identity_eligible is False


def test_model_identifiers_are_compared_exactly_without_alias_assumptions() -> None:
    provider = IdentityProvider(["gemini-3.5-flash"])
    engine = make_engine(
        provider,
        requested_model_id="models/gemini-3.5-flash",
    )

    execution = engine.run_baseline(make_seed())

    assert execution.model_identity_status is ModelIdentityStatus.MISMATCH
    assert execution.strict_model_identity_eligible is False


def test_failed_provider_request_is_accounted_once_and_keeps_diagnostics() -> None:
    class FailingProvider(TargetProvider):
        name = "failing-test"

        def generate(
            self,
            request: ProviderRequest,
            *,
            attempt_budget: RequestAttemptBudget,
            max_attempts: int,
            reserve_attempts: int = 0,
        ) -> ProviderResponse:
            assert attempt_budget.consume()
            raise TargetProviderError(
                "invalid_credentials",
                attempt_count=1,
                safe_message="provider request failed",
                diagnostics=[
                    TargetRequestDiagnostic(
                        requested_model_id=request.model_id,
                        request_latency_seconds=0.01,
                        attempt_number=1,
                        http_status_code=401,
                        error_category="invalid_credentials",
                    )
                ],
            )

    engine = make_engine(FailingProvider())

    execution = engine.run_baseline(make_seed())

    assert len(engine.experiment.executions) == 1
    assert engine.experiment.api_attempts_used == execution.api_attempt_count == 1
    assert len(engine.experiment.errors) == 1
    assert len(execution.request_diagnostics) == 1
    assert execution.request_diagnostics[0].http_status_code == 401
    assert engine.experiment.total_target_latency_seconds == execution.request_latency_seconds
