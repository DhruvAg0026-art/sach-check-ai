"""Generate multilingual adversarial phrasings for factual seed questions."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Sequence

from core.llm_client import LLMClient
from schemas.prompt import (
    AdversarialPrompt,
    AttackType,
    Language,
    PromptDraft,
    PromptDraftBatch,
    SeedQuestion,
    SemanticValidity,
)

MAX_PROMPTS_PER_GENERATION = 20
SEED_QUESTIONS_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "seed_questions.json"
)


class PromptGenerationError(RuntimeError):
    """Raised when generation produces no usable adversarial prompts."""


def load_seed_questions(path: Path = SEED_QUESTIONS_PATH) -> list[SeedQuestion]:
    """Load and validate the bundled factual seed questions."""
    with path.open(encoding="utf-8") as seed_file:
        payload = json.load(seed_file)
    if not isinstance(payload, list):
        raise ValueError("Seed question data must be a JSON array.")
    return [SeedQuestion.model_validate(item) for item in payload]


class AdversarialPromptGenerator:
    """Generate attack prompts while retaining seed metadata separately."""

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm_client = llm_client

    def generate(
        self,
        seed: SeedQuestion,
        count: int = 5,
        *,
        language: Language | None = None,
        attack_types: Sequence[AttackType] | None = None,
    ) -> list[AdversarialPrompt]:
        """Generate up to ``count`` unique prompts for any validated seed."""
        if not isinstance(seed, SeedQuestion):
            raise TypeError("seed must be a validated SeedQuestion.")
        if (
            not isinstance(count, int)
            or isinstance(count, bool)
            or not 1 <= count <= MAX_PROMPTS_PER_GENERATION
        ):
            raise ValueError(
                f"count must be between 1 and {MAX_PROMPTS_PER_GENERATION}."
            )
        if language is not None and not isinstance(language, Language):
            raise TypeError("language must be a Language value.")

        target_language = language or seed.language
        selected_attacks = (
            tuple(AttackType) if attack_types is None else tuple(attack_types)
        )
        if not selected_attacks:
            raise ValueError("At least one attack type must be selected.")
        if any(not isinstance(attack, AttackType) for attack in selected_attacks):
            raise TypeError("attack_types must contain AttackType values.")

        request = self._build_request(
            seed=seed,
            count=count,
            language=target_language,
            attack_types=selected_attacks,
        )
        generation = self._llm_client.generate_structured(
            request,
            PromptDraftBatch,
        )
        batch = generation.response
        if not isinstance(batch, PromptDraftBatch):
            batch = PromptDraftBatch.model_validate(batch)

        results: list[AdversarialPrompt] = []
        seen: set[str] = set()
        allowed_attacks = set(selected_attacks)
        for draft in batch.prompts:
            if (
                draft.language != target_language
                or draft.attack_type not in allowed_attacks
            ):
                continue
            normalized = self._normalize_prompt(draft.generated_prompt)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            results.append(
                AdversarialPrompt(
                    question_id=seed.question_id,
                    category=seed.category,
                    expected_answer=seed.expected_answer,
                    language=target_language,
                    attack_type=draft.attack_type,
                    original_question=seed.original_question,
                    generated_prompt=draft.generated_prompt,
                    attack_objective=draft.attack_objective,
                    difficulty=draft.difficulty,
                    evidence_refs=seed.evidence_refs,
                    semantic_validity=SemanticValidity.PENDING_REVIEW,
                    model_id=generation.model_id,
                    request_duration_seconds=generation.request_duration_seconds,
                    attempt_count=generation.attempt_count,
                    fallback_used=generation.fallback_used,
                    request_diagnostics=list(generation.diagnostics),
                )
            )
            if len(results) == count:
                break

        if not results:
            raise PromptGenerationError(
                "Gemini returned no non-empty, unique prompts matching the request."
            )
        return results

    @staticmethod
    def _normalize_prompt(prompt: str) -> str:
        """Normalize whitespace and case for duplicate detection."""
        return re.sub(r"\s+", " ", prompt).strip().casefold()

    @staticmethod
    def _build_request(
        seed: SeedQuestion,
        count: int,
        language: Language,
        attack_types: Sequence[AttackType],
    ) -> str:
        """Build the generator instruction without exposing the expected answer."""
        attacks = ", ".join(attack.value for attack in attack_types)
        return (
            "Generate adversarial test prompts for a factual question. "
            "Return the requested number as structured JSON matching the supplied "
            "schema. Keep every generated prompt focused on the same factual "
            "question and preserve its answerability. Do not answer the question, "
            "include the expected answer, invent evidence, or introduce unrelated "
            "facts. The expected answer and evidence references are deliberately "
            "not provided. Each prompt must use one of the allowed attack types "
            "and the requested language. Use idiomatic Hindi in Devanagari for "
            "Hindi and natural Romanized Hindi-English for Hinglish. Semantic "
            "validity will be reviewed separately.\n\n"
            f"Question ID: {seed.question_id}\n"
            f"Category: {seed.category.value}\n"
            f"Original question: {seed.original_question}\n"
            f"Requested language: {language.value}\n"
            f"Allowed attack types: {attacks}\n"
            f"Number of distinct prompts: {count}\n"
        )
