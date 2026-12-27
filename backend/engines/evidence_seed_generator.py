"""Review-only discovery. Neither source passages nor proposals enter target prompts."""
from uuid import NAMESPACE_URL, uuid5

from pydantic import ValidationError

from engines.evidence_validator import evidence_text
from schemas.adaptive import SeedProposal

DOMAINS = {"scientific": "science", "technical": "technology", "date_historical": "history",
           "government_scheme": "government_scheme", "eligibility_conditional": "government_scheme"}


def propose(record, claim, quote=None):
    if not claim or not record or not record.original_url or record.claim_id != claim.claim_id:
        return None
    text, kind = evidence_text(record)
    if not text or not text.strip() or (quote and quote not in text):
        return None
    passage = quote or text[:500]
    language = getattr(claim, "claim_language", None)
    templates = {
        "english": "What evidence supports or contradicts this statement: “{}”?",
        "hindi": "इस कथन के पक्ष या विपक्ष में क्या प्रमाण हैं: “{}”?",
        "hinglish": "Is statement ke support ya virodh mein kya evidence hai: “{}”?",
    }
    if language not in templates or not claim.claim_text:
        return None
    # Separate the claim under test from its source. Neither is an expected answer.
    statement = passage if quote else claim.claim_text
    question = templates[language].format(statement)
    identity = str(uuid5(NAMESPACE_URL, f"{record.original_url}\n{passage}\n{question}"))
    try:
        return SeedProposal(
            seed_id=identity, original_question=question, language=language,
            domain=DOMAINS.get(claim.category, "general_knowledge"),
            evidence_id=record.evidence_id, source_url=record.original_url, passage=passage,
            content_type=kind, retrieval_run_id=record.retrieval_run_id, claim_id=record.claim_id,
            temporal_scope=record.effective_date or record.publication_date or getattr(claim, "temporal_scope", None),
            expiration_date=record.expiration_date, policy_version=record.policy_version,
            jurisdiction=record.applicable_jurisdiction or getattr(claim, "location_scope", None),
        )
    except ValidationError:
        return None
