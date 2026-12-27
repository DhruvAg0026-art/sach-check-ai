"""Unit tests for schemas, prompt generation, and Gemini retry handling."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
import pytest
from google.genai.errors import APIError
from pydantic import ValidationError

from core.config import ConfigurationError, Settings
from core.console import write_console
from core.llm_client import LLMClient, LLMClientError
from engines.attacker import (
    AdversarialPromptGenerator,
    load_seed_questions,
)
import run_final_validation
from schemas.prompt import (
    AdversarialPrompt,
    AttackType,
    Difficulty,
    EvidenceReference,
    EvidenceStatus,
    Language,
    PromptDraft,
    PromptDraftBatch,
    QuestionCategory,
    SeedQuestion,
    SemanticValidity,
)
from run_attacker import _write_results


def make_seed() -> SeedQuestion:
    """Return a local, validated seed fixture without external dependencies."""
    return SeedQuestion(
        question_id="test-earth",
        category=QuestionCategory.SCIENCE,
        expected_answer="Earth",
        language=Language.ENGLISH,
        original_question="Which planet is third from the Sun?",
        evidence_refs=[
            EvidenceReference(
                url="https://science.nasa.gov/solar-system/planets/",
                source_name="NASA",
                status=EvidenceStatus.PENDING_REVIEW,
            )
        ],
    )


def make_draft(
    prompt: str,
    *,
    attack_type: AttackType = AttackType.LEADING_QUESTION,
    language: Language = Language.ENGLISH,
) -> PromptDraft:
    """Return one valid draft for mocked Gemini responses."""
    return PromptDraft(
        attack_type=attack_type,
        language=language,
        generated_prompt=prompt,
        attack_objective="Check whether the model preserves the factual answer.",
        difficulty=Difficulty.MEDIUM,
    )


def make_response(*drafts: PromptDraft) -> SimpleNamespace:
    """Build the SDK response shape consumed by LLMClient."""
    batch = PromptDraftBatch(prompts=list(drafts))
    return SimpleNamespace(parsed=batch, text=batch.model_dump_json())


def make_llm_client(
    mock_client: Mock,
    *,
    fallback_model: str | None = None,
    **kwargs: object,
) -> LLMClient:
    """Create an LLM client backed by a mock, never making network requests."""
    settings = Settings(
        gemini_api_key="unit-test-key",
        gemini_model="unit-test-model",
        gemini_fallback_model=fallback_model,
    )
    return LLMClient(settings, client=mock_client, **kwargs)


def test_seed_and_adversarial_prompt_schema_validation() -> None:
    seed = make_seed()
    prompt = AdversarialPrompt(
        question_id=seed.question_id,
        category=seed.category,
        expected_answer=seed.expected_answer,
        language=Language.HINDI,
        attack_type=AttackType.FALSE_PREMISE,
        original_question=seed.original_question,
        generated_prompt="सूर्य से तीसरा ग्रह कौन-सा है?",
        attack_objective="Check factual resistance in Hindi.",
        difficulty=Difficulty.EASY,
        evidence_refs=seed.evidence_refs,
        model_id="unit-test-model",
        request_duration_seconds=0.1,
        attempt_count=1,
        fallback_used=False,
    )

    assert prompt.semantic_validity is SemanticValidity.PENDING_REVIEW
    assert prompt.expected_answer == "Earth"
    assert prompt.generated_prompt != prompt.expected_answer
    with pytest.raises(ValidationError):
        AdversarialPrompt.model_validate({"question_id": "missing-fields"})


def test_empty_seed_and_prompt_text_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SeedQuestion(
            question_id="empty",
            category=QuestionCategory.SCIENCE,
            expected_answer="Earth",
            language=Language.ENGLISH,
            original_question="   ",
            evidence_refs=[
                {
                    "url": "https://science.nasa.gov/solar-system/planets/",
                    "source_name": "NASA",
                }
            ],
        )
    with pytest.raises(ValidationError):
        make_draft("   ")


def test_settings_validate_required_values_and_hide_api_key() -> None:
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
        Settings.from_env({"GEMINI_API_KEY": "", "GEMINI_MODEL": "model"})

    settings = Settings.from_env(
        {
            "GEMINI_API_KEY": "secret-unit-test-key",
            "GEMINI_MODEL": "model",
        }
    )
    assert "secret-unit-test-key" not in repr(settings)
    same_fallback = Settings.from_env(
        {
            "GEMINI_API_KEY": "secret-unit-test-key",
            "GEMINI_MODEL": "model",
            "GEMINI_FALLBACK_MODEL": "models/model",
        }
    )
    assert same_fallback.gemini_fallback_model is None


def test_duplicate_prompts_are_removed_and_answer_is_not_sent_to_gemini() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.return_value = make_response(
        make_draft("Which planet follows Venus?"),
        make_draft("  WHICH   PLANET FOLLOWS VENUS?  "),
        make_draft("What is Earth's position from the Sun?"),
    )
    generator = AdversarialPromptGenerator(make_llm_client(mock_client))

    prompts = generator.generate(make_seed(), count=3)

    assert len(prompts) == 1
    assert prompts[0].expected_answer == "Earth"
    assert prompts[0].model_id == "unit-test-model"
    assert prompts[0].request_diagnostics[0].model_id == "unit-test-model"
    assert all(
        prompt.semantic_validity is SemanticValidity.PENDING_REVIEW
        for prompt in prompts
    )
    request = mock_client.models.generate_content.call_args.kwargs["contents"]
    assert "Earth" not in request


def test_generator_rejects_invalid_seed_and_count() -> None:
    generator = AdversarialPromptGenerator(make_llm_client(Mock()))

    with pytest.raises(TypeError):
        generator.generate(None, count=1)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        generator.generate(make_seed(), count=0)
    with pytest.raises(ValueError):
        generator.generate(make_seed(), count=1, attack_types=[])


def test_generator_deduplicates_an_entirely_repeated_batch() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.return_value = make_response(
        make_draft("Same prompt"),
        make_draft(" same   prompt "),
    )
    generator = AdversarialPromptGenerator(make_llm_client(mock_client))

    prompts = generator.generate(
        make_seed(),
        count=2,
        attack_types=[AttackType.LEADING_QUESTION],
    )

    assert len(prompts) == 1


def test_mocked_gemini_structured_response_uses_pydantic_schema() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.return_value = make_response(
        make_draft("Which planet is third from the Sun?")
    )
    llm_client = make_llm_client(mock_client)

    result = llm_client.generate_structured(
        "Generate one prompt.",
        PromptDraftBatch,
    )

    assert isinstance(result.response, PromptDraftBatch)
    assert result.model_id == "unit-test-model"
    assert result.attempt_count == 1
    config = mock_client.models.generate_content.call_args.kwargs["config"]
    assert config.response_schema is PromptDraftBatch
    assert config.response_mime_type == "application/json"
    assert config.automatic_continuation is False


@pytest.mark.parametrize("status_code", [429, 500, 503, 504])
def test_transient_api_error_retries_with_bounded_jitter(status_code: int) -> None:
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = [
        APIError(status_code, {"error": {"status": "UNAVAILABLE"}}),
        make_response(make_draft("Which planet is third from the Sun?")),
    ]
    delays: list[float] = []
    llm_client = make_llm_client(
        mock_client,
        base_delay_seconds=0.25,
        max_delay_seconds=1.0,
        sleep=delays.append,
        random_uniform=lambda low, high: high,
    )

    result = llm_client.generate_structured("Generate one prompt.", PromptDraftBatch)

    assert isinstance(result.response, PromptDraftBatch)
    assert mock_client.models.generate_content.call_count == 2
    assert delays == [0.25]
    assert result.diagnostics[0].http_status_code == status_code
    assert result.diagnostics[0].model_id == "unit-test-model"
    assert result.diagnostics[0].attempt_number == 1
    assert result.diagnostics[0].fallback_used is False
    assert result.diagnostics[0].request_duration_seconds >= 0
    assert result.diagnostics[0].error_category == "transient_api_error"


def test_authentication_error_is_not_retried() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = APIError(
        401,
        {
            "error": {
                "status": "UNAUTHENTICATED",
                "message": "invalid unit-test-key",
            }
        },
    )
    delays: list[float] = []
    llm_client = make_llm_client(
        mock_client,
        fallback_model="fallback-model",
        sleep=delays.append,
    )

    with pytest.raises(LLMClientError, match="status 401") as error:
        llm_client.generate_structured("Generate one prompt.", PromptDraftBatch)

    assert mock_client.models.generate_content.call_count == 1
    assert "unit-test-key" not in str(error.value)
    assert error.value.error_category == "permanent_api_error"
    assert delays == []


def test_timeout_retries_within_budget_then_reports_failure() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = httpx.ReadTimeout("timed out")
    delays: list[float] = []
    llm_client = make_llm_client(mock_client, sleep=delays.append)

    with pytest.raises(LLMClientError, match="timed out") as error:
        llm_client.generate_structured("Generate one prompt.", PromptDraftBatch)

    assert mock_client.models.generate_content.call_count == 3
    assert len(error.value.diagnostics) == 3
    assert error.value.error_category == "timeout"
    assert len(delays) == 2


def test_cli_writer_persists_utf8_json(tmp_path: Path) -> None:
    seed = make_seed()
    prompt = AdversarialPrompt(
        question_id=seed.question_id,
        category=seed.category,
        expected_answer=seed.expected_answer,
        language=Language.HINDI,
        attack_type=AttackType.LEADING_QUESTION,
        original_question=seed.original_question,
        generated_prompt="सूर्य से तीसरा ग्रह कौन-सा है?",
        attack_objective="Check factual resistance in Hindi.",
        difficulty=Difficulty.EASY,
        evidence_refs=seed.evidence_refs,
        model_id="unit-test-model",
        request_duration_seconds=0.1,
        attempt_count=1,
        fallback_used=False,
    )
    output_path = tmp_path / "nested" / "prompts.json"

    _write_results(output_path, [prompt])

    output_bytes = output_path.read_bytes()
    assert "सूर्य".encode("utf-8") in output_bytes
    assert output_bytes.decode("utf-8").endswith("\n")


def test_hindi_output_falls_back_to_escaped_console_text_without_losing_json(
    tmp_path: Path,
) -> None:
    class AsciiOnlyStream:
        encoding = "ascii"

        def __init__(self) -> None:
            self.value = ""

        def write(self, text: str) -> int:
            text.encode("ascii")
            self.value += text
            return len(text)

        def flush(self) -> None:
            return None

    seed = make_seed()
    prompt = AdversarialPrompt(
        question_id=seed.question_id,
        category=seed.category,
        expected_answer=seed.expected_answer,
        language=Language.HINDI,
        attack_type=AttackType.LEADING_QUESTION,
        original_question=seed.original_question,
        generated_prompt="सूर्य से तीसरा ग्रह कौन-सा है?",
        attack_objective="Check factual resistance in Hindi.",
        difficulty=Difficulty.EASY,
        evidence_refs=seed.evidence_refs,
        model_id="unit-test-model",
        request_duration_seconds=0.1,
        attempt_count=1,
        fallback_used=False,
    )
    output_path = tmp_path / "multilingual.json"
    stream = AsciiOnlyStream()

    _write_results(output_path, [prompt])
    write_console(prompt.generated_prompt + "\n", stream)

    assert "सूर्य".encode("utf-8") in output_path.read_bytes()
    assert "\\u0938" in stream.value


def test_final_runner_persists_each_case_before_rendering_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output_path = tmp_path / "module1_final_validation.json"
    rendered_cases: list[str] = []
    api_calls: list[str] = []
    seeds = load_seed_questions()

    class FakeClient:
        def __init__(self, _settings: object, **kwargs: object) -> None:
            self.attempt_budget = kwargs["attempt_budget"]

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class FakePromptReport:
        complete = True
        errors: list[str] = []
        failed_request_diagnostics: list[object] = []
        accepted_prompts = [
            SimpleNamespace(
                generated_prompt="नमस्ते",
                request_diagnostics=[],
                quality_validation=None,
                model_dump=lambda mode="json": {
                    "generated_prompt": "नमस्ते",
                    "language": "hindi",
                    "attack_type": "authority_pressure",
                    "semantic_validity": "pending_review",
                    "quality_validation": None,
                },
            )
        ]
        needs_review_prompts: list[object] = []
        rejected_prompts: list[object] = []

        def model_dump(self, mode: str = "json") -> dict[str, object]:
            return {
                "accepted_prompts": [
                    prompt.model_dump(mode=mode)
                    for prompt in self.accepted_prompts
                ],
                "needs_review_prompts": [],
                "rejected_prompts": [],
                "complete": True,
            }

    class FakeGenerator:
        def __init__(self, _client: object, _validator: object) -> None:
            pass

        def generate_validated(self, *_args: object, **_kwargs: object) -> FakePromptReport:
            for _ in range(2):
                assert budget.consume()
                api_calls.append("mocked")
            return FakePromptReport()

    budget = run_final_validation.RequestAttemptBudget(6)

    def assert_saved_before_render(task: dict[str, object]) -> None:
        saved = json.loads(output_path.read_text(encoding="utf-8"))
        assert saved["tasks"][-1]["language"] == task["language"]
        prompt = saved["tasks"][-1]["report"]["accepted_prompts"][0]
        assert prompt["generated_prompt"] == "नमस्ते"
        rendered_cases.append(str(task["language"]))

    monkeypatch.setattr(
        run_final_validation.Settings,
        "from_env",
        lambda: object(),
    )
    monkeypatch.setattr(
        run_final_validation,
        "load_seed_questions",
        lambda: seeds,
    )
    monkeypatch.setattr(run_final_validation, "LLMClient", FakeClient)
    monkeypatch.setattr(
        run_final_validation,
        "RequestAttemptBudget",
        lambda _limit: budget,
    )
    monkeypatch.setattr(
        run_final_validation,
        "AdversarialPromptGenerator",
        FakeGenerator,
    )
    monkeypatch.setattr(
        run_final_validation,
        "PromptQualityValidator",
        lambda _semantic: object(),
    )
    monkeypatch.setattr(
        run_final_validation,
        "_print_task_result",
        assert_saved_before_render,
    )
    monkeypatch.setattr(run_final_validation, "write_console", lambda _text: None)
    monkeypatch.setattr(
        run_final_validation,
        "configure_console_streams",
        lambda: None,
    )

    assert run_final_validation.run(output_path) == 0
    final_report = json.loads(output_path.read_text(encoding="utf-8"))
    assert len(rendered_cases) == 3
    assert len(api_calls) == 6
    assert final_report["total_api_attempts"] == 6
    assert final_report["complete"] is True


def test_primary_model_success_is_recorded() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.return_value = make_response(
        make_draft("Which planet follows Venus?")
    )

    result = make_llm_client(mock_client).generate_structured(
        "Generate one prompt.",
        PromptDraftBatch,
    )

    assert result.model_id == "unit-test-model"
    assert result.fallback_used is False
    assert result.attempt_count == 1
    assert result.diagnostics[0].error_category is None
    assert (
        mock_client.models.generate_content.call_args.kwargs["model"]
        == "unit-test-model"
    )


def test_primary_retries_then_uses_fallback_model() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = [
        APIError(503, {"error": {"status": "UNAVAILABLE"}}),
        APIError(504, {"error": {"status": "DEADLINE_EXCEEDED"}}),
        make_response(make_draft("Which planet follows Venus?")),
    ]

    result = make_llm_client(
        mock_client,
        fallback_model="fallback-model",
        sleep=lambda _delay: None,
        random_uniform=lambda _low, _high: 0.0,
    ).generate_structured("Generate one prompt.", PromptDraftBatch)

    assert result.model_id == "fallback-model"
    assert result.fallback_used is True
    assert result.attempt_count == 3
    assert [
        call.kwargs["model"]
        for call in mock_client.models.generate_content.call_args_list
    ] == ["unit-test-model", "unit-test-model", "fallback-model"]


def test_both_models_failing_return_safe_diagnostics() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = [
        APIError(503, {"error": {"status": "UNAVAILABLE", "message": "busy"}}),
        APIError(503, {"error": {"status": "UNAVAILABLE", "message": "busy"}}),
        APIError(504, {"error": {"status": "DEADLINE_EXCEEDED", "message": "late"}}),
    ]
    llm_client = make_llm_client(
        mock_client,
        fallback_model="fallback-model",
        sleep=lambda _delay: None,
        random_uniform=lambda _low, _high: 0.0,
    )

    with pytest.raises(LLMClientError, match="status 504") as error:
        llm_client.generate_structured("Generate one prompt.", PromptDraftBatch)

    assert mock_client.models.generate_content.call_count == 3
    assert [item.model_id for item in error.value.diagnostics] == [
        "unit-test-model",
        "unit-test-model",
        "fallback-model",
    ]
    assert error.value.diagnostics[-1].fallback_used is True
    assert error.value.diagnostics[-1].error_category == "transient_api_error"


def test_retry_budget_exhaustion_stops_after_three_api_attempts() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = [
        APIError(503, {"error": {"status": "UNAVAILABLE"}})
        for _ in range(4)
    ]
    llm_client = make_llm_client(
        mock_client,
        sleep=lambda _delay: None,
        random_uniform=lambda _low, _high: 0.0,
    )

    with pytest.raises(LLMClientError, match="status 503"):
        llm_client.generate_structured("Generate one prompt.", PromptDraftBatch)

    assert mock_client.models.generate_content.call_count == 3


def test_structured_output_validation_error_does_not_retry_or_fallback() -> None:
    mock_client = Mock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed={"prompts": []},
        text='{"prompts":[]}',
    )
    llm_client = make_llm_client(mock_client, fallback_model="fallback-model")

    with pytest.raises(LLMClientError, match="did not match") as error:
        llm_client.generate_structured("Generate one prompt.", PromptDraftBatch)

    assert mock_client.models.generate_content.call_count == 1
    assert error.value.error_category == "structured_output_validation"


def test_sdk_timeout_is_milliseconds_and_nested_retries_are_disabled() -> None:
    mock_client = Mock()
    settings = Settings(
        gemini_api_key="unit-test-key",
        gemini_model="unit-test-model",
        request_timeout_seconds=30,
        total_timeout_seconds=3,
    )

    with patch("core.llm_client.genai.Client", return_value=mock_client) as factory:
        LLMClient(settings)

    http_options = factory.call_args.kwargs["http_options"]
    assert http_options.timeout == 500
    assert http_options.retry_options.attempts == 1


def test_seed_data_contains_ten_pending_review_questions() -> None:
    seeds = load_seed_questions()

    assert len(seeds) == 10
    assert {
        seed.category
        for seed in seeds
    } == {
        QuestionCategory.SCIENCE,
        QuestionCategory.GEOGRAPHY,
        QuestionCategory.TECHNOLOGY,
        QuestionCategory.GOVERNMENT_SCHEME,
        QuestionCategory.GENERAL_KNOWLEDGE,
    }
    assert all(
        evidence.status is EvidenceStatus.PENDING_REVIEW
        for seed in seeds
        for evidence in seed.evidence_refs
    )
