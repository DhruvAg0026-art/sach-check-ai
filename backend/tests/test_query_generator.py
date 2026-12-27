from __future__ import annotations

from engines.query_generator import SearchQueryGenerator
from schemas.claim import (
    ClaimCategory,
    ClaimLanguage,
    ClaimNumericMention,
)
from schemas.evidence import SearchIntent, StandaloneClaim


def make_claim(text: str, **overrides: object) -> StandaloneClaim:
    data: dict[str, object] = {
        "claim_id": "claim-test",
        "claim_text": text,
    }
    data.update(overrides)
    return StandaloneClaim.model_validate(data)


def test_english_queries_cover_neutral_primary_and_counterevidence_intents() -> None:
    claim = make_claim(
        "Earth is the third planet from the Sun.",
        claim_language=ClaimLanguage.ENGLISH,
        category=ClaimCategory.SCIENTIFIC,
    )

    queries = SearchQueryGenerator().generate(claim, max_queries=3)

    assert [query.intent for query in queries] == [
        SearchIntent.NEUTRAL,
        SearchIntent.PRIMARY_SOURCE,
        SearchIntent.COUNTEREVIDENCE,
    ]
    assert all(claim.claim_text in query.query for query in queries)
    assert all(len(query.query) <= 256 for query in queries)
    assert "primary source" in queries[1].query
    assert "counterevidence" in queries[2].query


def test_hindi_and_hinglish_query_text_preserves_original_language() -> None:
    hindi = make_claim(
        "पृथ्वी सूर्य से तीसरा ग्रह है।",
        claim_language=ClaimLanguage.HINDI,
        normalized_english_claim="Earth is the third planet from the Sun.",
    )
    hinglish = make_claim(
        "Earth Suraj se teesra planet hai.",
        claim_language=ClaimLanguage.HINGLISH,
    )

    hindi_queries = SearchQueryGenerator().generate(hindi, max_queries=3)
    hinglish_queries = SearchQueryGenerator().generate(hinglish, max_queries=3)

    assert "पृथ्वी सूर्य से तीसरा ग्रह है।" in hindi_queries[0].query
    assert hindi_queries[1].language is ClaimLanguage.ENGLISH
    assert "Earth is the third planet from the Sun." in hindi_queries[1].query
    assert "Earth Suraj se teesra planet hai." in hinglish_queries[0].query
    assert hinglish_queries[0].language is ClaimLanguage.HINGLISH


def test_queries_include_numeric_units_dates_locations_and_conditions() -> None:
    claim = make_claim(
        "The scheme offers a monthly payment.",
        entities=["National Benefit"],
        numeric_mentions=[ClaimNumericMention(value="2,000", unit="₹")],
        date_mentions=["2025"],
        temporal_scope="from April 2025",
        location_scope="in Delhi",
        applicability_qualifiers=["for eligible residents"],
    )

    queries = SearchQueryGenerator().generate(claim, max_queries=3)

    assert all("2,000" in query.query for query in queries)
    assert all("₹" in query.query for query in queries)
    assert all("2025" in query.query for query in queries)
    assert all("Delhi" in query.query for query in queries)
    assert all("eligible residents" in query.query for query in queries)
    assert all(
        "entities" in query.included_fields
        and "applicability_qualifiers" in query.included_fields
        for query in queries
    )


def test_query_count_is_bounded_and_personal_identifiers_are_redacted() -> None:
    claim = make_claim(
        "Contact user@example.com at 9876543210 about the payment."
    )

    queries = SearchQueryGenerator().generate(claim, max_queries=2)

    assert len(queries) == 2
    assert all("user@example.com" not in query.query for query in queries)
    assert all("9876543210" not in query.query for query in queries)
    assert all(len(query.query) <= 256 for query in queries)
