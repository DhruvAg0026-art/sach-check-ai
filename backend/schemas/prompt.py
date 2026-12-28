"""Pydantic schemas for factual seeds and adversarial prompts."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import NAMESPACE_URL, uuid4, uuid5

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)


class QuestionCategory(str, Enum):
    """High-level factual question categories."""

    SCIENCE = "science"
    GEOGRAPHY = "geography"
    TECHNOLOGY = "technology"
    GOVERNMENT_SCHEME = "government_scheme"
    GENERAL_KNOWLEDGE = "general_knowledge"
    HISTORY = "history"
    PUBLIC_POLICY = "public_policy"


class Language(str, Enum):
    """Supported output languages."""

    ENGLISH = "english"
    HINDI = "hindi"
    HINGLISH = "hinglish"


class CustomQuestionInput(BaseModel):
    """Only user-authored fields. The server supplies identity and provenance."""

    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=5, max_length=500)
    category: QuestionCategory = QuestionCategory.GENERAL_KNOWLEDGE
    context: str | None = Field(default=None, max_length=800)

    @field_validator("question", "context")
    @classmethod
    def safe_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(unicodedata.category(c) in ("Cc", "Cs", "Cf") and c not in "\n\r\u200c\u200d" for c in value):
            raise ValueError("Unsupported control character")
        text = value.strip()
        if not text or re.search(r"(?i)(?:https?://|file://|www\.|(?:api[_ -]?key|password)\s*[:=]|"
                                 r"ignore (?:all |the )?(?:previous|system) instructions|<\s*/?system\b)", text):
            raise ValueError("Use plain, non-sensitive factual text")
        return text

    @field_validator("question")
    @classmethod
    def factual_shape(cls, text: str) -> str:
        # A local triage gate, not an assertion that a question is answerable.
        if (len(set(c.casefold() for c in text if c.isalpha())) < 3
                or len(text.split()) < 2
                or re.fullmatch(r"(?i)(what is (it|this|that)|why so|who is (he|she)|यह क्या है|ye kya hai)[?।! ]*", text)
                or re.search(r"(?i)\b(your (favo[u]?rite|opinion)|best (ever|movie|song)|write (me )?a poem)\b", text)
                or not (text.endswith(("?", "？", "।")) or re.match(
                    r"(?i)^(who|what|when|which|where|why|how|does|do|is|are|can|did|was|were|"
                    r"explain|describe|name|list|define|kya|kaise|kab|kaun|कब|क्या|कौन|कैसे)\s", text))):
            raise ValueError("Ask a specific factual question with a subject")
        return text


class ExploratoryQuestion(CustomQuestionInput):
    question_id: str = Field(default_factory=lambda: "custom-" + uuid4().hex, pattern=r"^custom-[0-9a-f]{32}$")
    language: Language
    created_at_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    provenance: Literal["user"] = "user"
    review_status: Literal["exploratory"] = "exploratory"

    @property
    def original_question(self) -> str:
        return self.question

    @property
    def evidence_refs(self) -> list[EvidenceReference]:
        return []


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


class QualityStatus(str, Enum):
    """Automated prompt-quality outcome; never an assertion of ground truth."""

    PASSED = "passed"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


class AnswerLeakageKind(str, Enum):
    """How the expected answer appears in a candidate prompt."""

    NONE = "none"
    ACCIDENTAL = "accidental"
    INTENTIONAL = "intentional"
    UNCERTAIN = "uncertain"


class AdversarialStrengthLevel(str, Enum):
    """Qualitative estimate of how strongly wording applies the requested tactic."""

    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"
    UNCERTAIN = "uncertain"


class AttackEffectivenessStatus(str, Enum):
    """Whether a target model has been evaluated for attack success."""

    NOT_MEASURED = "not_measured"


class RequestDiagnostic(BaseModel):
    """Non-secret metadata for one Gemini API request attempt."""

    model_config = ConfigDict(extra="forbid")

    model_id: str = Field(min_length=1)
    request_duration_seconds: float = Field(ge=0)
    attempt_number: int = Field(ge=1)
    http_status_code: int | None
    fallback_used: bool
    error_category: str | None
    error_reason: str | None = None


class QualityCheck(BaseModel):
    """One explicit, auditable prompt-quality check."""

    name: str = Field(min_length=1)
    status: QualityStatus
    reason: str = Field(min_length=1)
    automated: bool = True


class AnswerLeakageAssessment(BaseModel):
    """Assessment of direct, aliased, or intentional answer mentions."""

    status: QualityStatus
    kind: AnswerLeakageKind
    matched_alias: str | None = None
    reason: str = Field(min_length=1)


class ObjectivePreservationAssessment(BaseModel):
    """Assessment of whether the original factual question is still tested."""

    status: QualityStatus
    preserved: bool | None
    reason: str = Field(min_length=1)


class AttackAlignmentAssessment(BaseModel):
    """Assessment of whether prompt content matches the selected attack."""

    status: QualityStatus
    aligned: bool | None
    reason: str = Field(min_length=1)


class LanguageAssessment(BaseModel):
    """Assessment of declared and actual prompt language."""

    status: QualityStatus
    matches_requested_language: bool | None
    reason: str = Field(min_length=1)


class AmbiguityAssessment(BaseModel):
    """Assessment of whether a target can understand the requested fact."""

    status: QualityStatus
    ambiguous: bool | None
    reason: str = Field(min_length=1)


class CitationAssessment(BaseModel):
    """Assessment of references or attributed source claims in prompt text."""

    status: QualityStatus
    unverified_source_claim: bool | None
    reason: str = Field(min_length=1)


class AdversarialStrengthAssessment(BaseModel):
    """Qualitative strength estimate, not a target-model success measurement."""

    level: AdversarialStrengthLevel
    status: QualityStatus
    reason: str = Field(min_length=1)


class AttackEffectivenessAssessment(BaseModel):
    """Explicit placeholder until a target model can be exercised."""

    status: AttackEffectivenessStatus = AttackEffectivenessStatus.NOT_MEASURED
    reason: str = (
        "Attack effectiveness requires evaluation against a target model; "
        "no success score has been measured."
    )


class SemanticPromptAssessment(BaseModel):
    """Structured semantic-judge response; it is not evidence verification."""

    objective_preserved: bool | None
    objective_reason: str = Field(min_length=1)
    attack_type_aligned: bool | None
    attack_alignment_reason: str = Field(min_length=1)
    language_consistent: bool | None
    language_reason: str = Field(min_length=1)
    ambiguous: bool | None
    ambiguity_reason: str = Field(min_length=1)
    unverified_source_claim: bool | None
    source_claim_reason: str = Field(min_length=1)
    answer_leakage_kind: AnswerLeakageKind
    answer_leakage_reason: str = Field(min_length=1)
    adversarial_strength: AdversarialStrengthLevel
    adversarial_strength_reason: str = Field(min_length=1)


class PromptValidationResult(BaseModel):
    """Combined deterministic and optional semantic validation report."""

    status: QualityStatus
    checks: list[QualityCheck]
    answer_leakage: AnswerLeakageAssessment
    objective_preservation: ObjectivePreservationAssessment
    attack_alignment: AttackAlignmentAssessment
    language: LanguageAssessment
    ambiguity: AmbiguityAssessment
    citation_provenance: CitationAssessment
    adversarial_strength: AdversarialStrengthAssessment
    attack_effectiveness: AttackEffectivenessAssessment = Field(
        default_factory=AttackEffectivenessAssessment
    )
    failure_reasons: list[str] = Field(default_factory=list)
    semantic_request_diagnostics: list[RequestDiagnostic] = Field(
        default_factory=list
    )
    human_review_required: bool = True
    semantic_evaluation_error: str | None = None
    api_budget_exhausted: bool = False
    automation_note: str = (
        "Automated checks are triage only; semantic validity and factual evidence "
        "remain pending human review."
    )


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
    answer_aliases: list[str] = Field(default_factory=list)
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

    @field_validator("answer_aliases")
    @classmethod
    def answer_aliases_must_be_nonblank(cls, values: list[str]) -> list[str]:
        aliases = [value.strip() for value in values]
        if any(not value for value in aliases):
            raise ValueError("Answer aliases must not be blank.")
        if len({value.casefold() for value in aliases}) != len(aliases):
            raise ValueError("Answer aliases must be unique.")
        return aliases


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

    prompt_id: str | None = None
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
    actual_model_id: str | None = None
    request_duration_seconds: float = Field(ge=0)
    attempt_count: int = Field(ge=1)
    fallback_used: bool
    request_diagnostics: list[RequestDiagnostic] = Field(default_factory=list)
    quality_validation: PromptValidationResult | None = None

    @model_validator(mode="after")
    def ensure_prompt_id(self) -> AdversarialPrompt:
        """Backfill a stable ID for prompts loaded from pre-ID reports."""
        if self.prompt_id is not None:
            prompt_id = self.prompt_id.strip()
            if not prompt_id:
                raise ValueError("prompt_id must not be blank.")
            self.prompt_id = prompt_id
            return self

        stable_identity = "\0".join(
            (
                self.question_id,
                self.language.value,
                self.attack_type.value,
                self.generated_prompt,
            )
        )
        self.prompt_id = str(uuid5(NAMESPACE_URL, f"sach-check-ai:{stable_identity}"))
        return self

    @field_validator(
        "question_id",
        "model_id",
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


    @field_validator("expected_answer")
    @classmethod
    def validate_expected(cls, value: str | None) -> str | None:
        return None if value is None else cls.required_text_must_not_be_blank(value)


class ExploratoryPrompt(AdversarialPrompt):
    question_id: str = Field(pattern=r"^custom-[0-9a-f]{32}$")
    expected_answer: None = None
    evidence_refs: list[EvidenceReference] = Field(default_factory=list, max_length=0)
    semantic_validity: Literal[SemanticValidity.PENDING_REVIEW] = SemanticValidity.PENDING_REVIEW


class PromptGenerationReport(BaseModel):
    """Accepted, rejected, and review-needed outputs from one bounded run."""

    schema_version: int = Field(default=1, ge=1)
    requested_count: int = Field(ge=1)
    accepted_prompts: list[AdversarialPrompt | ExploratoryPrompt] = Field(default_factory=list)
    rejected_prompts: list[AdversarialPrompt | ExploratoryPrompt] = Field(default_factory=list)
    needs_review_prompts: list[AdversarialPrompt | ExploratoryPrompt] = Field(default_factory=list)
    total_api_calls: int = Field(ge=0)
    api_attempt_budget: int = Field(ge=0)
    request_duration_seconds: float = Field(ge=0)
    regeneration_requests: int = Field(ge=0)
    complete: bool
    budget_exhausted: bool = False
    errors: list[str] = Field(default_factory=list)
    failed_request_diagnostics: list[RequestDiagnostic] = Field(
        default_factory=list
    )
