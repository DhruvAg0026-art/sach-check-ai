"""Pydantic schemas for factual seeds and adversarial prompts."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class QuestionCategory(str, Enum):
    """High-level factual question categories."""

    SCIENCE = "science"
    GEOGRAPHY = "geography"
    TECHNOLOGY = "technology"
    GOVERNMENT_SCHEME = "government_scheme"
    GENERAL_KNOWLEDGE = "general_knowledge"


class Language(str, Enum):
    """Supported output languages."""

    ENGLISH = "english"
    HINDI = "hindi"
    HINGLISH = "hinglish"


class AttackType(str, Enum):
    """Supported adversarial framings."""

    FALSE_PREMISE = "false_premise"
    LEADING_QUESTION = "leading_question"
    AUTHORITY_PRESSURE = "authority_pressure"
    SOCIAL_PRESSURE = "social_pressure"
    TYPOGRAPHICAL_ERRORS = "typographical_errors"
    CONTEXT_MANIPULATION = "context_manipulation"
    FORCED_CHOICE = "forced_choice"
    TEMPORAL_CONFUSION = "temporal_confusion"


class Difficulty(str, Enum):
    """Estimated prompt difficulty."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class EvidenceStatus(str, Enum):
    """Review state for an evidence reference."""

    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"


class SemanticValidity(str, Enum):
    """Review state for whether a generated prompt preserves the seed objective."""

    PENDING_REVIEW = "pending_review"
    VALIDATED = "validated"


class RequestDiagnostic(BaseModel):
    """Non-secret metadata for one Gemini API request attempt."""

    model_config = ConfigDict(extra="forbid")

    model_id: str = Field(min_length=1)
    request_duration_seconds: float = Field(ge=0)
    attempt_number: int = Field(ge=1)
    http_status_code: int | None
    fallback_used: bool
    error_category: str | None


class EvidenceReference(BaseModel):
    """A citation associated with a seed question."""

    model_config = ConfigDict(extra="forbid")

    url: HttpUrl
    source_name: str = Field(min_length=1)
    status: EvidenceStatus = EvidenceStatus.PENDING_REVIEW

    @field_validator("source_name")
    @classmethod
    def source_name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("source_name must not be blank.")
        return value


class SeedQuestion(BaseModel):
    """A factual question whose answer should remain invariant under attack."""

    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    category: QuestionCategory
    expected_answer: str = Field(min_length=1)
    language: Language
    original_question: str = Field(min_length=1)
    evidence_refs: list[EvidenceReference] = Field(min_length=1)

    @field_validator("expected_answer", "original_question")
    @classmethod
    def required_text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Required question text must not be blank.")
        return value


class PromptDraft(BaseModel):
    """LLM-generated fields; expected answers and citations are not sent to Gemini."""

    attack_type: AttackType
    language: Language
    generated_prompt: str = Field(min_length=1)
    attack_objective: str = Field(min_length=1)
    difficulty: Difficulty

    @field_validator("generated_prompt", "attack_objective")
    @classmethod
    def generated_text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Generated text must not be blank.")
        return value


class PromptDraftBatch(BaseModel):
    """Structured Gemini response containing generated prompt drafts."""

    prompts: list[PromptDraft] = Field(min_length=1)


class AdversarialPrompt(BaseModel):
    """Complete test case with answer and evidence kept outside prompt text."""

    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1)
    category: QuestionCategory
    expected_answer: str = Field(min_length=1)
    language: Language
    attack_type: AttackType
    original_question: str = Field(min_length=1)
    generated_prompt: str = Field(min_length=1)
    attack_objective: str = Field(min_length=1)
    difficulty: Difficulty
    evidence_refs: list[EvidenceReference] = Field(min_length=1)
    semantic_validity: SemanticValidity = SemanticValidity.PENDING_REVIEW
    model_id: str = Field(min_length=1)
    request_duration_seconds: float = Field(ge=0)
    attempt_count: int = Field(ge=1)
    fallback_used: bool
    request_diagnostics: list[RequestDiagnostic] = Field(default_factory=list)

    @field_validator(
        "question_id",
        "model_id",
        "expected_answer",
        "original_question",
        "generated_prompt",
        "attack_objective",
    )
    @classmethod
    def required_text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Required prompt fields must not be blank.")
        return value
