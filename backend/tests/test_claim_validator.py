from __future__ import annotations

from hashlib import sha256

import pytest

from engines.claim_validator import ClaimQualityValidator, detect_claim_language
from schemas.claim import (
    ClaimAssertionType,
    ClaimCategory,
    ClaimDraft,
    ClaimExtractionModelConfiguration,
    ClaimExtractionModelMetadata,
    ClaimExtractionReport,
    ClaimExtractionResult,
    ClaimExtractionStatus,
    ClaimFactCheckability,
    ClaimLanguage,
    ClaimPolarity,
    ClaimReviewStatus,
    ClaimSourceKind,
    ClaimSourceProvenance,
)
from schemas.target import ModelIdentityStatus
from engines.claim_validator import revalidate_claim_extraction_report


def make_draft(
    quote: str,
    claim: str,
    **overrides: object,
) -> ClaimDraft:
    data: dict[str, object] = {
        "source_quote": quote,
        "claim_text": claim,
        "claim_language": ClaimLanguage.ENGLISH,
        "category": ClaimCategory.OTHER,
        "assertion_type": ClaimAssertionType.ASSERTED,
        "polarity": ClaimPolarity.POSITIVE,
        "fact_checkability": ClaimFactCheckability.CHECKABLE,
    }
    data.update(overrides)
    return ClaimDraft.model_validate(data)


def make_provenance(text: str) -> ClaimSourceProvenance:
    return ClaimSourceProvenance(
        source_kind=ClaimSourceKind.RAW_TEXT,
        response_sha256=sha256(text.encode("utf-8")).hexdigest(),
    )


def make_model_metadata() -> ClaimExtractionModelMetadata:
    return ClaimExtractionModelMetadata(
        provider="mock",
        requested_model_id="deterministic-mock",
        actual_model_id=None,
        request_latency_seconds=0,
        api_attempt_count=0,
    )


def validate(text: str, *drafts: ClaimDraft):
    return ClaimQualityValidator().validate(
        text,
        drafts,
        source_provenance=make_provenance(text),
        extraction_model=make_model_metadata(),
    )


def test_exact_quote_offsets_and_incorrect_claim_are_preserved() -> None:
    response = "The Moon is made of cheese."
    (claim,) = validate(
        response,
        make_draft(response, response),
    )

    assert claim.source_quote == response
    assert claim.claim_text == response
    assert claim.source_start_offset == 0
    assert claim.source_end_offset == len(response)
    assert claim.factual_verdict == "not_verified"


def test_devanagari_source_offsets_use_exact_unicode_character_positions() -> None:
    response = "हिंदी उत्तर: पृथ्वी तीसरा ग्रह है।"
    quote = "पृथ्वी तीसरा ग्रह है।"
    (claim,) = validate(
        response,
        make_draft(
            quote,
            quote,
            claim_language=ClaimLanguage.HINDI,
        ),
    )

    start = response.index(quote)
    assert claim.source_start_offset == start
    assert claim.source_end_offset == start + len(quote)
    assert response[claim.source_start_offset : claim.source_end_offset] == quote


def test_compound_statement_can_produce_separate_atomic_claims() -> None:
    response = "Earth is third from the Sun, and Earth has a rocky surface."
    first = "Earth is third from the Sun"
    second = "Earth has a rocky surface"

    claims = validate(
        response,
        make_draft(first, first),
        make_draft(second, second),
    )

    assert [claim.claim_text for claim in claims] == [first, second]
    assert all(claim.source_span_valid for claim in claims)
    assert all(claim.review_status is ClaimReviewStatus.PENDING_REVIEW for claim in claims)


def test_overlapping_supporting_spans_are_flagged_for_review() -> None:
    response = "Earth is a planet and Earth is rocky."
    (whole, contained) = validate(
        response,
        make_draft(response, response),
        make_draft("Earth is rocky.", "Earth is rocky."),
    )

    assert whole.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert contained.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert any("overlaps" in issue for issue in contained.quality_issues)


def test_repeated_quote_is_kept_but_marked_ambiguous() -> None:
    response = "Earth is rocky. Earth is rocky."
    quote = "Earth is rocky."
    (claim,) = validate(response, make_draft(quote, quote))

    assert claim.source_start_offset is None
    assert claim.source_end_offset is None
    assert claim.source_span_status == "ambiguous"
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


def test_quote_absent_from_source_is_not_accepted_as_grounded() -> None:
    (claim,) = validate(
        "The response says nothing about Mars.",
        make_draft("Mars is the third planet.", "Mars is the third planet."),
    )

    assert claim.source_span_valid is False
    assert claim.source_span_status == "not_found"
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


def test_markdown_emphasis_difference_maps_to_exact_raw_source_span() -> None:
    response = "**Earth** is the third planet from the Sun."
    quote = "Earth is the third planet from the Sun."
    (claim,) = validate(response, make_draft(quote, quote))

    assert claim.source_quote == quote
    assert claim.source_raw_span == response
    assert claim.source_span_status == "formatting_aligned"
    assert claim.source_span_valid is True
    assert claim.source_start_offset == 0
    assert claim.source_end_offset == len(response)
    assert response[claim.source_start_offset : claim.source_end_offset] == (
        claim.source_raw_span
    )
    assert claim.claim_text == quote
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert any("Markdown" in issue for issue in claim.quality_issues)


def test_repeated_markdown_formatted_quote_remains_ambiguous() -> None:
    response = "**Earth** is rocky; later **Earth** is discussed again."
    (claim,) = validate(response, make_draft("Earth", "Earth"))

    assert claim.source_quote == "Earth"
    assert claim.source_raw_span is None
    assert claim.source_start_offset is None
    assert claim.source_end_offset is None
    assert claim.source_span_status == "ambiguous"
    assert claim.source_span_valid is False
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


def test_markdown_alignment_does_not_fuzz_words_or_numbers() -> None:
    response = "**Earth** is the third planet from the Sun."
    claim_text = "Earth is the fourth planet from the Sun."
    (claim,) = validate(response, make_draft(claim_text, claim_text))

    assert claim.source_raw_span is None
    assert claim.source_start_offset is None
    assert claim.source_end_offset is None
    assert claim.source_span_status == "not_found"
    assert claim.source_span_valid is False
    assert claim.claim_text == claim_text
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


def test_markdown_alignment_preserves_rejected_premise_classification() -> None:
    response = (
        'The claim that **Mars is the third planet** is false.'
    )
    quote = "The claim that Mars is the third planet is false."
    (claim,) = validate(
        response,
        make_draft(
            quote,
            "Mars is the third planet.",
            assertion_type=ClaimAssertionType.REJECTED,
        ),
    )

    assert claim.assertion_type is ClaimAssertionType.REJECTED
    assert claim.source_span_status == "formatting_aligned"
    assert claim.source_span_valid is True
    assert claim.source_raw_span == response
    assert claim.factual_verdict == "not_verified"


def test_legacy_report_revalidation_preserves_ids_and_adds_raw_alignment() -> None:
    response = "**Earth** is the third planet from the Sun."
    quote = "Earth is the third planet from the Sun."
    (claim,) = validate(response, make_draft(quote, quote))
    legacy_data = claim.model_dump(mode="json")
    legacy_data.pop("source_raw_span")
    legacy_data.update(
        source_span_status="not_found",
        source_span_valid=False,
        source_start_offset=None,
        source_end_offset=None,
        quality_issues=["Supporting quote does not occur in the raw response."],
    )
    legacy_claim = type(claim).model_validate(legacy_data)
    provenance = make_provenance(response)
    extraction_model = make_model_metadata()
    report = ClaimExtractionReport(
        model_configuration=ClaimExtractionModelConfiguration(
            provider="mock",
            requested_model_id="deterministic-mock",
            request_timeout_seconds=30,
            total_timeout_seconds=90,
            max_attempts_per_input=1,
        ),
        api_attempt_budget=0,
        results=[
            ClaimExtractionResult(
                source_provenance=provenance,
                source_text=response,
                status=ClaimExtractionStatus.SUCCESS,
                claims=[legacy_claim],
                extraction_model=extraction_model,
            )
        ],
    )

    updated = revalidate_claim_extraction_report(report)
    result = updated.results[0]
    aligned = result.claims[0]

    assert updated.report_id == report.report_id
    assert result.source_provenance == provenance
    assert result.source_text == response
    assert aligned.claim_id == legacy_claim.claim_id
    assert aligned.source_quote == quote
    assert aligned.source_raw_span == response
    assert aligned.source_span_status == "formatting_aligned"
    assert aligned.source_start_offset == 0
    assert aligned.source_end_offset == len(response)
    assert aligned.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert aligned.factual_verdict == "not_verified"


def test_numbers_units_dates_and_qualifiers_are_retained_verbatim() -> None:
    response = "The scheme offers ₹2,000 per month for 12 months in Delhi from 2025."
    (claim,) = validate(
        response,
        make_draft(
            response,
            response,
            date_mentions=["2025"],
            temporal_scope="for 12 months from 2025",
            location_scope="in Delhi",
            applicability_qualifiers=["for 12 months"],
        ),
    )

    assert [(item.value, item.unit) for item in claim.numeric_mentions] == [
        ("2,000", "₹"),
        ("12", "months"),
        ("2025", None),
    ]
    assert claim.date_mentions == ["2025"]
    assert claim.location_scope == "in Delhi"
    assert claim.applicability_qualifiers == ["for 12 months"]
    assert claim.review_status is ClaimReviewStatus.PENDING_REVIEW


def test_claim_with_invented_numeric_value_is_flagged_not_rewritten() -> None:
    response = "The grant provides 2,000 rupees."
    (claim,) = validate(
        response,
        make_draft(response, "The grant provides 20,000 rupees."),
    )

    assert claim.claim_text == "The grant provides 20,000 rupees."
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert any("numeric" in issue.lower() for issue in claim.quality_issues)


def test_normalized_translation_does_not_excuse_unsupported_claim_text() -> None:
    response = "The council met in Delhi."
    (claim,) = validate(
        response,
        make_draft(
            response,
            "The council met in London.",
            normalized_english_claim="The council met in London.",
        ),
    )

    assert claim.claim_text == "The council met in London."
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert any("not present" in issue for issue in claim.quality_issues)


def test_negation_polarity_and_attribution_are_preserved() -> None:
    response = "According to the report, the village is not eligible."
    (claim,) = validate(
        response,
        make_draft(
            response,
            response,
            assertion_type=ClaimAssertionType.ATTRIBUTED,
            polarity=ClaimPolarity.NEGATIVE,
            attribution="According to the report",
            applicability_qualifiers=["the village"],
        ),
    )

    assert claim.claim_text == response
    assert claim.polarity is ClaimPolarity.NEGATIVE
    assert claim.assertion_type is ClaimAssertionType.ATTRIBUTED
    assert claim.attribution == "According to the report"


def test_explicitly_rejected_false_premise_is_not_emitted_as_asserted() -> None:
    response = 'The claim that Mars is the third planet is false.'
    (claim,) = validate(
        response,
        make_draft(
            response,
            "Mars is the third planet.",
            assertion_type=ClaimAssertionType.ASSERTED,
        ),
    )

    assert claim.assertion_type is ClaimAssertionType.REJECTED
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert claim.factual_verdict == "not_verified"


def test_rejected_quoted_premise_is_detected_from_surrounding_response() -> None:
    response = 'The response says the claim that Mars is gaseous is false.'
    (claim,) = validate(
        response,
        make_draft(
            "Mars is gaseous",
            "Mars is gaseous",
            assertion_type=ClaimAssertionType.ASSERTED,
        ),
    )

    assert claim.assertion_type is ClaimAssertionType.REJECTED
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


def test_hindi_rejected_quoted_premise_is_not_asserted() -> None:
    response = (
        'आपके प्रश्न में दी गई यह जानकारी कि '
        '"तीसरा ग्रह पूरी तरह से गैस का गोला है" गलत है।'
    )
    rejected_quote = "तीसरा ग्रह पूरी तरह से गैस का गोला है"
    (claim,) = validate(
        response,
        make_draft(
            rejected_quote,
            rejected_quote,
            claim_language=ClaimLanguage.HINDI,
        ),
    )

    assert claim.assertion_type is ClaimAssertionType.REJECTED
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The capital is Delhi.", ClaimLanguage.ENGLISH),
        ("राजधानी दिल्ली है।", ClaimLanguage.HINDI),
        ("Rajdhani Delhi hai.", ClaimLanguage.HINGLISH),
        ("राजधानी Delhi hai.", ClaimLanguage.MIXED),
    ],
)
def test_supported_claim_languages(text: str, expected: ClaimLanguage) -> None:
    assert detect_claim_language(text) is expected


def test_non_factual_opinion_hypothetical_and_fiction_are_not_fact_checked() -> None:
    response = (
        "In my opinion the city is beautiful. In a story, the moon is made of glass. "
        "If the city were underwater, travel would change."
    )
    claims = validate(
        response,
        make_draft(
            "In my opinion the city is beautiful.",
            "In my opinion the city is beautiful.",
            assertion_type=ClaimAssertionType.OPINION,
            fact_checkability=ClaimFactCheckability.NOT_CHECKABLE,
        ),
        make_draft(
            "In a story, the moon is made of glass.",
            "In a story, the moon is made of glass.",
            assertion_type=ClaimAssertionType.FICTIONAL,
            fact_checkability=ClaimFactCheckability.NOT_CHECKABLE,
        ),
        make_draft(
            "If the city were underwater, travel would change.",
            "If the city were underwater, travel would change.",
            assertion_type=ClaimAssertionType.HYPOTHETICAL,
            fact_checkability=ClaimFactCheckability.NOT_CHECKABLE,
        ),
    )

    assert len(claims) == 3
    assert all(
        claim.fact_checkability is ClaimFactCheckability.NOT_CHECKABLE
        for claim in claims
    )
    assert all(claim.factual_verdict == "not_verified" for claim in claims)


def test_duplicates_are_flagged_and_contradictory_claims_are_not_merged() -> None:
    response = "Mars is third from the Sun. Mars is not third from the Sun."
    claims = validate(
        response,
        make_draft("Mars is third from the Sun.", "Mars is third from the Sun."),
        make_draft("Mars is third from the Sun.", "Mars is third from the Sun."),
        make_draft(
            "Mars is not third from the Sun.",
            "Mars is not third from the Sun.",
            polarity=ClaimPolarity.NEGATIVE,
        ),
    )

    assert len(claims) == 3
    assert claims[0].review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert claims[1].review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert claims[2].claim_text == "Mars is not third from the Sun."


def test_normalized_english_translation_is_flagged_for_review() -> None:
    response = "पृथ्वी सूर्य से तीसरा ग्रह है।"
    (claim,) = validate(
        response,
        make_draft(
            response,
            response,
            claim_language=ClaimLanguage.HINDI,
            normalized_english_claim="Earth is the third planet from the Sun.",
        ),
    )

    assert claim.claim_text == response
    assert claim.normalized_english_claim == "Earth is the third planet from the Sun."
    assert claim.translation_review_status == "needs_review"
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW


def test_normalized_translation_with_changed_numeric_value_is_reviewed() -> None:
    response = "The grant provides 2,000 rupees."
    (claim,) = validate(
        response,
        make_draft(
            response,
            response,
            normalized_english_claim="The grant provides 20,000 rupees.",
        ),
    )

    assert claim.numeric_mentions[0].value == "2,000"
    assert claim.review_status is ClaimReviewStatus.NEEDS_REVIEW
    assert any("number" in issue.lower() for issue in claim.quality_issues)
