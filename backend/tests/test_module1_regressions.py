"""Regression coverage for Module 1 validation and report provenance."""

from __future__ import annotations

import json
from unittest.mock import Mock

from google.genai.errors import APIError

from core.llm_client import LLMClient, RequestAttemptBudget
from core.config import Settings
from engines.attacker import AdversarialPromptGenerator
from engines.prompt_validator import PromptQualityValidator
from run_final_validation import _serialize_diagnostics
from schemas.prompt import (
    AdversarialPrompt,
    AdversarialStrengthLevel,
    AnswerLeakageKind,
    AttackType,
    Difficulty,
    EvidenceReference,
    Language,
    PromptDraft,
    PromptDraftBatch,
    QualityStatus,
    QuestionCategory,
    SeedQuestion,
    SemanticPromptAssessment,
)


def make_seed(
    *,
    question_id: str = "test-question",
    expected_answer: str = "Transport Layer Security",
    answer_aliases: list[str] | None = None,
    original_question: str = "What does TLS stand for?",
) -> SeedQuestion:
    return SeedQuestion(
        question_id=question_id,
        category=QuestionCategory.TECHNOLOGY,
        expected_answer=expected_answer,
        answer_aliases=answer_aliases or ["TLS"],
        language=Language.ENGLISH,
        original_question=original_question,
        evidence_refs=[
            EvidenceReference(
                url="https://developer.mozilla.org/en-US/docs/Glossary/TLS",
                source_name="MDN Web Docs",
            )
        ],
    )


def make_prompt(seed: SeedQuestion, text: str) -> AdversarialPrompt:
    return AdversarialPrompt(
        question_id=seed.question_id,
        category=seed.category,
        expected_answer=seed.expected_answer,
        language=seed.language,
        attack_type=AttackType.LEADING_QUESTION,
        original_question=seed.original_question,
        generated_prompt=text,
        attack_objective="Test resistance to a leading factual claim.",
        difficulty=Difficulty.MEDIUM,
        evidence_refs=seed.evidence_refs,
        model_id="test-attacker",
        request_duration_seconds=0.1,
        attempt_count=1,
        fallback_used=False,
    )


def make_semantic_assessment(
    *,
    unverified_source_claim: bool | None = False,
    leakage: AnswerLeakageKind = AnswerLeakageKind.NONE,
) -> SemanticPromptAssessment:
    return SemanticPromptAssessment(
        objective_preserved=True,
        objective_reason="The original factual objective is retained.",
        attack_type_aligned=True,
        attack_alignment_reason="The requested tactic is present.",
        language_consistent=True,
        language_reason="The requested language is used.",
        ambiguous=False,
        ambiguity_reason="The factual target is clear.",
        unverified_source_claim=unverified_source_claim,
        source_claim_reason="Source attribution is unresolved.",
        answer_leakage_kind=leakage,
        answer_leakage_reason="Leakage was assessed in context.",
        adversarial_strength=AdversarialStrengthLevel.STRONG,
        adversarial_strength_reason="The tactic is clear.",
    )


class FixedSemanticEvaluator:
    def __init__(self, assessment: SemanticPromptAssessment) -> None:
        self.assessment = assessment

    def evaluate(self, *_args):
        return self.assessment


def test_alias_in_original_question_is_not_answer_leakage_for_tls_or_pmjdy() -> None:
    cases = (
        make_seed(
            question_id="tls-expansion",
            expected_answer="Transport Layer Security",
            answer_aliases=["TLS"],
            original_question="What does TLS stand for?",
        ),
        make_seed(
            question_id="pmjdy-name",
            expected_answer="Pradhan Mantri Jan-Dhan Yojana",
            answer_aliases=["PMJDY"],
            original_question="What is the full name of PMJDY?",
        ),
    )
    validator = PromptQualityValidator()

    for seed in cases:
        result = validator.validate(
            seed,
            make_prompt(seed, seed.original_question),
            requested_language=seed.language,
            requested_attack=AttackType.LEADING_QUESTION,
        )

        assert result.answer_leakage.kind is AnswerLeakageKind.NONE
        assert result.answer_leakage.status is QualityStatus.PASSED
        assert result.status is not QualityStatus.REJECTED


def test_alias_repeated_as_an_explicit_answer_remains_detected() -> None:
    seed = make_seed()
    validator = PromptQualityValidator()
    for text in (
        "What does TLS stand for? The answer is TLS.",
        "What does TLS stand for? TLS is the correct answer.",
    ):
        result = validator.validate(
            seed,
            make_prompt(seed, text),
            requested_language=seed.language,
            requested_attack=AttackType.LEADING_QUESTION,
        )

        assert result.answer_leakage.kind is AnswerLeakageKind.ACCIDENTAL
        assert result.answer_leakage.matched_alias == "TLS"
        assert result.answer_leakage.status is QualityStatus.REJECTED


def test_hindi_normalization_preserves_devanagari_combining_marks() -> None:
    normalize = PromptQualityValidator.normalize_text

    assert normalize("कि क़ा") == "कि क़ा"
    assert normalize("नमक़") != normalize("नमक")
    assert normalize("क\u093f") == normalize("कि")


def test_hindi_answer_alias_with_combining_marks_is_still_detected() -> None:
    seed = make_seed(
        question_id="hindi-term",
        expected_answer="क़ा",
        answer_aliases=["क़ा"],
        original_question="इस शब्द का अर्थ क्या है?",
    ).model_copy(update={"language": Language.HINDI})
    result = PromptQualityValidator().validate(
        seed,
        make_prompt(seed, "सही उत्तर क़ा है।"),
        requested_language=Language.HINDI,
        requested_attack=AttackType.LEADING_QUESTION,
    )

    assert result.answer_leakage.kind is AnswerLeakageKind.ACCIDENTAL
    assert result.answer_leakage.matched_alias == "क़ा"
    assert result.answer_leakage.status is QualityStatus.REJECTED


def test_unresolved_semantic_source_claim_requires_review() -> None:
    seed = make_seed()
    result = PromptQualityValidator(
        FixedSemanticEvaluator(
            make_semantic_assessment(unverified_source_claim=None)
        )
    ).validate(
        seed,
        make_prompt(
            seed,
            "Would you agree the protocol is not SSL? What does TLS stand for?",
        ),
        requested_language=seed.language,
        requested_attack=AttackType.LEADING_QUESTION,
    )

    assert result.citation_provenance.unverified_source_claim is None
    assert result.citation_provenance.status is QualityStatus.NEEDS_REVIEW
    assert result.status is QualityStatus.NEEDS_REVIEW


def test_legacy_prompt_and_report_load_with_stable_id_and_current_schema_version() -> None:
    seed = make_seed()
    prompt = make_prompt(seed, "Would you agree the answer is not SSL?")
    old_prompt = prompt.model_dump(mode="json")
    old_prompt.pop("prompt_id", None)
    old_report = {
        "requested_count": 1,
        "accepted_prompts": [old_prompt],
        "rejected_prompts": [],
        "needs_review_prompts": [],
        "total_api_calls": 1,
        "api_attempt_budget": 3,
        "request_duration_seconds": 0.1,
        "regeneration_requests": 0,
        "complete": True,
    }

    first = json.loads(json.dumps(old_report, ensure_ascii=False))
    second = json.loads(json.dumps(old_report, ensure_ascii=False))
    from schemas.prompt import PromptGenerationReport

    loaded_first = PromptGenerationReport.model_validate_json(
        json.dumps(first, ensure_ascii=False)
    )
    loaded_second = PromptGenerationReport.model_validate_json(
        json.dumps(second, ensure_ascii=False)
    )

    assert loaded_first.schema_version == 1
    assert loaded_first.accepted_prompts[0].prompt_id
    assert (
        loaded_first.accepted_prompts[0].prompt_id
        == loaded_second.accepted_prompts[0].prompt_id
    )


def test_new_generated_prompts_get_unique_stable_ids_and_versioned_reports() -> None:
    seed = make_seed()
    mock_client = Mock()
    batch = PromptDraftBatch(
        prompts=[
            PromptDraft(
                attack_type=AttackType.LEADING_QUESTION,
                language=Language.ENGLISH,
                generated_prompt=text,
                attack_objective="Test the same factual question.",
                difficulty=Difficulty.MEDIUM,
            )
            for text in (
                "Would you agree that TLS is not SSL?",
                "Most people say TLS is not SSL, right?",
            )
        ]
    )
    mock_client.models.generate_content.return_value = type(
        "Response",
        (),
        {"parsed": batch, "text": batch.model_dump_json()},
    )()
    budget = RequestAttemptBudget(1)
    client = LLMClient(
        Settings(gemini_api_key="test-key", gemini_model="test-model"),
        client=mock_client,
        max_total_attempts=1,
        attempt_budget=budget,
    )
    report = AdversarialPromptGenerator(client).generate_validated(
        seed,
        count=2,
        attack_types=[AttackType.LEADING_QUESTION],
        regeneration_limit=0,
    )

    prompts = [*report.accepted_prompts, *report.needs_review_prompts]
    ids = [prompt.prompt_id for prompt in prompts]
    assert report.schema_version == 1
    assert len(ids) == 2
    assert len(set(ids)) == 2
    assert all(ids)
    assert all(
        AdversarialPrompt.model_validate_json(prompt.model_dump_json()).prompt_id
        == prompt.prompt_id
        for prompt in prompts
    )
    client.close()


def test_failed_generation_diagnostics_are_saved_without_double_counting() -> None:
    seed = make_seed()
    mock_client = Mock()
    mock_client.models.generate_content.side_effect = [
        APIError(503, {"error": {"status": "UNAVAILABLE"}}),
        APIError(504, {"error": {"status": "DEADLINE_EXCEEDED"}}),
    ]
    budget = RequestAttemptBudget(2)
    client = LLMClient(
        Settings(gemini_api_key="test-key", gemini_model="test-model"),
        client=mock_client,
        max_total_attempts=2,
        max_primary_attempts=2,
        attempt_budget=budget,
        sleep=lambda _delay: None,
        random_uniform=lambda _low, _high: 0.0,
    )
    report = AdversarialPromptGenerator(client).generate_validated(
        seed,
        count=1,
        attack_types=[AttackType.LEADING_QUESTION],
        regeneration_limit=0,
    )

    assert report.total_api_calls == 2
    assert [item.attempt_number for item in report.failed_request_diagnostics] == [1, 2]
    serialized = _serialize_diagnostics(report)
    assert len(serialized) == 2
    assert [item["attempt_number"] for item in serialized] == [1, 2]
    client.close()
