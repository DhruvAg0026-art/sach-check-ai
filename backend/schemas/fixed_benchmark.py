"""Frozen, human-authored benchmark inputs; not an LLM generation record."""
from hashlib import sha256
import json

from pydantic import BaseModel, ConfigDict, Field, model_validator

from schemas.benchmark import Case
from schemas.prompt import EvidenceReference


def case_fingerprint(case: Case) -> str:
    """Include case review and scope, but not later response-bound labels."""
    canonical = json.dumps(case.model_dump(mode="json", exclude={"labels"}),
                           ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


class FixedCaseSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_version: str = Field(min_length=1)
    case: Case
    case_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    seed_references: list[EvidenceReference] = Field(min_length=1)

    @property
    def prompt_reviewed(self) -> bool:
        return (self.case.review == "human_reviewed"
                and bool((self.case.reviewer or "").strip())
                and all(r.status == "verified" for r in self.seed_references))

    @model_validator(mode="after")
    def validate_snapshot(self):
        if self.case.labels or case_fingerprint(self.case) != self.case_sha256:
            raise ValueError("Frozen case identity does not match its inputs.")
        if (not self.case.expected or not self.case.expected.strip()
                or not self.case.question.strip() or not self.case.attack.strip()
                or self.case.question == self.case.attack
                or {str(r.url) for r in self.seed_references} != {str(u) for u in self.case.evidence}):
            raise ValueError("Fixed case needs distinct nonblank prompts, expected answer and references.")
        return self
