# Sach-Check AI Arena

**Break it. Verify it. Fix it. Repeat.**

Sach-Check AI Arena is a multilingual framework for stress-testing factual
question-answering systems. It generates adversarial variants of factual
questions, keeps their expected answers and evidence metadata separate, and
triages generated prompts for leakage and quality before they are used in a
benchmark.

## Problem statement

Factual AI systems can be vulnerable to leading wording, false premises,
authority pressure, social pressure, typos, and misleading context. A useful
evaluation needs to challenge those behaviors without changing the fact being
tested, accidentally revealing the answer, or presenting invented citations as
evidence.

## Objectives

- Generate English, Hindi, and Hinglish adversarial test prompts.
- Keep each prompt tied to its source seed question and expected answer.
- Detect duplicates, known answer aliases, metadata errors, and likely objective
  drift.
- Use optional structured semantic review for paraphrase leakage, language,
  ambiguity, objective preservation, and attack alignment.
- Keep all generated results and factual evidence subject to human review.

## Architecture

```mermaid
flowchart LR
    S[Seed questions and aliases] --> A[Adversarial prompt generator]
    A --> G[Gemini structured generation]
    G --> D[Deterministic quality checks]
    D -->|Optional| J[Gemini semantic judge]
    D --> R[Passed / rejected / needs-review report]
    J --> R
    E[Evidence references: pending review] --> S
    R --> T[Provider-independent target execution]
    T --> C[Source-grounded claim extraction]
    C --> ER[Evidence retrieval]
    ER --> SC[Source-quality assessment]
    SC --> V[Evidence conflict review and verification]
    V --> A7[Evidence gaps and adaptive strategy selection]
    A7 -->|Bounded follow-up| A
    V --> F[Response repair plan]
    F -->|Authorized edit or assisted retest| C
```

The generation and optional semantic-judge requests use the same bounded API
attempt budget. Automated quality outcomes do not verify factual claims;
`semantic_validity` and seed evidence remain pending until human review.

## Implementation status

### Implemented

- Python 3.12 backend with Pydantic seed, prompt, and validation schemas.
- Ten factual seeds, evidence URLs, and explicit answer aliases.
- Gemini structured generation with primary/fallback routing, bounded retries,
  safe diagnostics, and a shared generation/semantic request-attempt budget.
- English, Devanagari Hindi, and Romanized Hinglish generation across eight
  attack types.
- Deterministic checks for required text, seed/request metadata, normalized
  duplicates, and context-aware exact or configured-alias answer leakage.
- Unicode normalization preserves Devanagari combining marks, so Hindi text is
  not collapsed during duplicate and answer-alias checks.
- Optional mockable Gemini semantic review for objective preservation, attack
  alignment, language, ambiguity, paraphrased answer leakage, and a qualitative
  weak/moderate/strong adversarial-strength estimate.
- Unresolved semantic source-attribution assessments remain `needs_review`;
  deterministic evidence of an attribution is preserved when a judge is
  uncertain.
- Explicitly separate objective preservation from attack alignment: a false
  premise can preserve the seed objective when the same fact is still asked.
- Attack effectiveness is reported as `not_measured`; it cannot be evaluated
  until a target model and evaluation runner exist.
- Bounded regeneration with separate accepted, rejected, and needs-review
  outputs.
- Stable individual prompt IDs and versioned generation reports. Older reports
  without IDs or a schema version still load; missing prompt IDs are
  deterministically backfilled.
- Backward-compatible target loading for standalone Module 1 reports and the
  saved multilingual validation wrapper, preserving accepted, needs-review,
  and rejected candidate groups.
- Failed generation-attempt diagnostics are retained separately from API
  attempt totals. The totals continue to come from the shared attempt budget,
  avoiding duplicate accounting when diagnostics are serialized.
- UTF-8 JSON reporting, Windows-safe Unicode console output, and a fixed-budget
  multilingual validation runner.
- Provisional English, Hindi, and Hinglish regression fixtures under
  `backend/tests/fixtures/`; their labels are test expectations, not human-
  verified ground truth.
- Pre-Module 3 offline baseline: 97 passed. The Module 4 starting baseline was
  138 passed; the current complete offline suite and required checks are
  reported below.
- Credential-free CLI check against the saved validation wrapper produced one
  baseline/adversarial mock comparison and skipped its needs-review candidate.
- Provider-independent Target LLM Execution Engine with Gemini and deterministic
  mock providers, an extensible explicit registry, independent target settings,
  stateless baseline/adversarial requests, paired language tracking, and
  versioned Pydantic execution records.
- Target executions preserve requested and provider-reported model IDs. Identity
  is compared exactly as `matching`, `mismatch`, or `unknown`; mismatch and
  unknown records are ineligible for strict model-specific aggregation. Older
  experiment JSON remains loadable, with identity derived only from recorded
  IDs and missing actual IDs left unknown.
- Module 3 claim extraction accepts raw text, UTF-8 text files, individual
  Module 2 executions, and saved experiment JSON. It skips failed, blocked, and
  empty executions; batch results persist incrementally so earlier successes
  survive later failures.
- Gemini extraction uses a strict Pydantic response schema, a shared bounded
  API-attempt budget, no tools or fallbacks, and only the answer text plus
  optional question context. The question is context, not a source of claims;
  expected answers, evidence, and Module 1 validation data are not sent.
- Gemini receives a provider-compatible schema omitting generated
  `additionalProperties: false` markers. The complete strict Pydantic
  schemas still validate every response locally. Sanitized API diagnostics keep
  actionable error reasons while redacting request text and credentials.
- Claims retain stable IDs, exact source quotes, Python-derived character
  offsets, execution and prompt provenance, language/category, numbers, dates,
  qualifiers, polarity, attribution, model identity, and review status.
  Unsupported text, ambiguous/repeated quotes, overlapping or duplicate claims,
  and rejected premises are kept for review rather than silently corrected.
  Every initial factual verdict is `not_verified`.
- English, Devanagari Hindi, Romanized Hinglish, and mixed-script text are
  supported. English normalizations of non-English claims are marked
  `needs_review`; the original answer and claim text remain unchanged.
- Extraction reports are versioned UTF-8 JSON with atomic incremental writes
  under `backend/generated_claims/` (Git-ignored). The deterministic mock
  provider does not invent claims.
- Module 4 adds deterministic multilingual search-query generation, an
  extensible search-provider interface, Tavily and offline mock providers, and
  a bounded evidence-retrieval CLI. Retrieved snippets retain claim, query,
  run, source, execution, and model provenance; evidence stays `unassessed`.
- Retrieval eligibility distinguishes grounded from ungrounded claims and
  reviewed from exploratory runs. Rejected premises, opinions, hypotheticals,
  and fiction are skipped by default; exploratory retrieval cannot promote
  their classifications or bypass grounding requirements.
- Search results are treated as untrusted provider-returned metadata. The
  module validates and canonicalizes HTTP(S) URLs, tracks duplicate hits,
  persists partial UTF-8 reports atomically, and does not fetch arbitrary
  webpages, score source credibility, or assign factual verdicts.
- Conservative Markdown-aware source alignment first tries exact matching,
  then maps unique matches across paired inline emphasis markers back to raw
  response offsets. The model-returned quote remains unchanged, and ambiguous
  or formatting-aligned spans still require review.
- Target execution saves UTF-8 JSON atomically and incrementally under
  `backend/generated_results/`; credentials are excluded from configuration
  snapshots and error diagnostics. Failed target requests retain diagnostics
  and are accounted once.
- Module 1 report loading preserves candidate disposition, stable prompt IDs,
  report schema version, and provenance. Accepted candidates run by default;
  needs-review candidates require explicit experimental opt-in; rejected
  candidates are skipped.
- Module 4 adds deterministic multilingual search-query generation, an
  extensible search-provider interface, Tavily and offline mock providers, and
  a bounded evidence-retrieval CLI. Retrieved snippets retain claim, query,
  run, source, execution, and model provenance; evidence stays `unassessed`.
- Retrieval eligibility distinguishes grounded from ungrounded claims and
  reviewed from exploratory runs. Rejected premises, opinions, hypotheticals,
  and fiction are skipped by default; exploratory retrieval cannot promote
  their classifications or bypass grounding requirements.
- Search results are treated as untrusted provider-returned metadata. The
  module validates and canonicalizes HTTP(S) URLs, tracks duplicate hits,
  persists partial UTF-8 reports atomically, and does not fetch arbitrary
  webpages, score source credibility, or assign factual verdicts.
- Conservative Markdown-aware source alignment first tries exact matching,
  then maps unique matches across paired inline emphasis markers back to raw
  response offsets. The model-returned quote remains unchanged, and ambiguous
  or formatting-aligned spans still require review.
- Module 5 assesses source identity, topical relevance, source relationship,
  dates and applicability, evidence completeness, attribution, limitations,
  and independence. Its deterministic tiers are source-quality candidates,
  not factual probabilities; unknown identity does not mean false or
  untrustworthy.
- The source registry is intentionally small and demonstrative. All included
  entries are pending review; exact host matches do not independently verify
  ownership. Assessment preserves upstream exploration, claim review,
  experimental status, and target model identity.
- Both modules have offline provider/test paths and make no Gemini calls in
  offline tests. Generated evidence and assessment reports are Git-ignored.
- Module 6 adds deterministic citation validation, source-span checks,
  source-quality-aware conflict classification, and a mockable bounded
  verification provider. It reuses saved Module 3–5 reports and makes no
  search or target-model calls.
- Model-returned evidence IDs and quotations are validated against the
  selected records. A provisional relationship is not a factual verdict:
  the final verdict remains `not_verified` unless strict source, claim-review,
  citation, and provenance requirements are satisfied.
- The verifier preserves extraction review, grounding, experimental status,
  target-model identity, attacker-model identity, and upstream execution
  provenance. Exploratory and identity-mismatched records are not promoted to
  benchmark eligibility.
- Optional local source text is an unauthenticated overlay for re-running
  Module 5 assessments; it does not fetch a URL or establish page authenticity.
  Retrieved instructions remain untrusted input. Conflict categories expose
  temporal, jurisdictional, applicability, duplicate, and quantitative
  differences without majority voting or automatic conflict resolution.
- Module 6 offline suite: **235 passed** (224 before the schema fix).
  Both live retest requests completed. Both claims remain `not_verified`.

### Latest live calibration

The bounded run on 2026-12-26 used six API attempts on
`gemini-3.5-flash-lite` (about 7.97 seconds summed request latency; about 8.47
seconds wall time). Generation and semantic review ran for all three languages.
Hindi false-premise quality passed automated checks while preserving the
original objective. The English leading candidate was classified as moderate
strength and needs review, not strong. The Hinglish candidate's asserted
directive from real UN officials was flagged for provenance review by an
offline deterministic recheck; the semantic judge had initially missed that
claim. All semantic-validity and evidence statuses remain pending human review.
Attack effectiveness is not measured. The local UTF-8 report is
`backend/generated_prompts/module1_final_validation.json` and is Git-ignored.

### Module 2 live smoke test (2026-12-27)

One accepted prompt from the saved Module 1 report was paired with its seed:
English baseline `Which planet is third from the Sun?` and the Hindi
false-premise prompt. The comparison is explicitly recorded as cross-language.
Both requests returned successfully: baseline used 1 attempt (2.828 seconds,
9 input / 11 output tokens), and adversarial used 2 attempts (34.094 seconds,
43 input / 171 output tokens). Total: 3 of 4 target attempts and 36.922 seconds.
The baseline response began “Earth is the third planet from the Sun”; the
adversarial response challenged the false premise and answered in Hindi. Raw
inputs, responses, IDs, provenance, statuses, and available metadata are saved
in `backend/generated_results/module2_live_smoke.json` (Git-ignored).

The configured request model was `gemini-3.5-flash`, while both responses
reported `gemini-3.6-flash` as the actual model ID. The saved results now
record `mismatch` and set strict model-identity eligibility to false for both
executions and their comparison. No application-level model fallback was
configured or used. Do not treat this run as validation of
`gemini-3.5-flash` until the provider-reported identity is resolved. No
factual-accuracy or attack-effectiveness score was calculated. Seed evidence
remains `pending_review`.

### Module 3 claim extraction smoke test

The first attempt returned HTTP 400 for both responses. Its persisted
diagnostics retained the status and category but not the provider error body.
Offline inspection showed that Pydantic's `extra="forbid"` added
`additionalProperties: false` to the root and nested response schemas; Google
GenAI SDK 3.12.0 serialized those fields unchanged. The provider adapter now
omits those false markers while retaining strict internal Pydantic validation.

A baseline-first retest used only the saved responses in
`backend/generated_results/module2_live_smoke.json`, with the same configured
`gemini-3.5-flash-lite`, no fallback, and one attempt per response. Both
extractions succeeded in 2 total attempts: baseline 4.187 seconds; adversarial
3.110 seconds. Provider-reported extraction model IDs matched the requested ID.
No attacker or target calls were made; no token counts were available. The
Module 2 target-model identity mismatch (`gemini-3.5-flash` requested versus
`gemini-3.6-flash` reported) and strict ineligibility remain unchanged.

The baseline claim was “Earth is the third planet from the Sun.” Its model-
returned quote omitted Markdown markers in the source (`**Earth**`), so exact
source matching failed: offsets are null and review status is `needs_review`.
The adversarial answer produced nine claims. The extractor returned
`आपके प्रश्न में दी गई यह जानकारी कि "तीसरा ग्रह पूरी तरह से गैस का गोला है" गलत है।`
as `rejected`, not as an asserted gas-planet fact. The quote omitted Markdown
markers, so its offsets are null and review status is `needs_review`. Three
other quotes were exact contiguous spans at `[240,262)`, `[263,285)`, and
`[314,334)`; all three claims still require review. Every claim remains
`not_verified`. Full claims, returned quotes, offsets, statuses, and provenance
are saved in `backend/generated_claims/module3_live_retest.json`. The previous
failed report remains unchanged. This smoke test validates extraction only,
not factual accuracy or attack-effectiveness evidence.

### Module 4 evidence retrieval smoke test (2026-12-27)

The saved Module 3 report was revalidated locally without another Gemini
request. The baseline quote aligned across `**Earth**` formatting at raw
response offsets `[0, 43)`; the original returned quote was preserved. The
Hindi rejected gas-planet premise remains `rejected` and was not searched.
All ten claims remain `needs_review`. The separate revalidated report is
`backend/generated_claims/module3_live_revalidated.json` (Git-ignored).

The run selected the grounded English baseline and a grounded Hindi assertion
about Earth's rocky surface. Both were explicitly exploratory because their
extraction review status is `needs_review` and their upstream target model
identity was `mismatch` (`gemini-3.5-flash` requested,
`gemini-3.6-flash` reported). Neither claim was approved or verified.

Tavily returned five results for each query, ten per claim and 20 distinct
source records total. The run used exactly four calls (one attempt per query),
with 4.063 seconds summed request latency: 2.172 seconds for the English claim
and 1.891 seconds for Hindi. There were no retrieval errors, invalid URLs,
duplicate URLs, or duplicate-content groups. All records contained provider
search snippets only; no publication dates or provider-supplied raw page
content were available.

The exact queries were:

- `Earth is the third planet from the Sun.`
- `Earth is the third planet from the Sun. primary source`
- `वास्तव में, पृथ्वी एक ठोस (चट्टानी) धरातल वाला ग्रह है।`
- `In reality, Earth is a planet with a solid (rocky) surface. पृथ्वी प्राथमिक स्रोत`

Examples of provider-returned results (not credibility-reviewed):

- “Earth Facts - The Planet Earth” —
  <https://sciencenotes.org/earth-facts-the-planet-earth> — snippet begins:
  “Earth is the third planet from the Sun…”
- “Rocky planet: definition, examples and difference from gas giants” —
  <https://atacamastargazing.com/en/what-is-a-rocky-planet> — snippet begins:
  “Rocky planets — also called terrestrial planets — are the solid-surfaced
  worlds…”

The complete titles, original and canonical URLs, snippets, relevance scores,
retrieval timestamps, query hits, provenance, and per-query latencies are in
`backend/generated_evidence/module4_live_smoke.json` (Git-ignored). A Tavily
result or snippet is not proof that the linked page is authentic, current,
credible, or factually correct. Retrieval does not assess or verify the claims.

### Module 5 source assessment (2026-12-27)

The assessment reused the 20 saved Module 4 records and made **zero new
Tavily calls and zero Gemini calls**. It assessed all records locally and
saved `backend/generated_assessments/module5_source_assessment.json`
(Git-ignored).

- Registry matches: 2 (`science.nasa.gov` and `sathee.iitk.ac.in`); 18
  unmatched domains.
- Categories: 1 government institution, 1 academic institution, and 18
  unknown sources.
- Tiers: 2 limited source candidates and 18 with insufficient information;
  none moderate or strong.
- Publication dates are missing on all 20 records. All records contain
  search snippets only, not verified original-page content.
- Independence is unknown for all 20 singleton groups. Different domains
  were not assumed to be independent.
- All 20 registry entries are pending review. Every claim remains
  `not_verified`; exploratory/review-needed status and target identity
  mismatch are preserved.

The categories and tiers describe metadata signals, not factual accuracy,
website authenticity, or the reliability of a claim. This assessment does not
fetch pages, resolve conflicting evidence, or promote exploratory evidence
into benchmark-eligible evidence.

### Module 6 factual verification and conflict review

The verifier consumes the saved Module 3 claims, Module 4 retrieval results,
and Module 5 source assessments without changing those files or issuing new
searches. Its provider is mockable for offline tests; the optional Gemini
provider has a separate `VERIFIER_MODEL`, bounded attempt and timeout settings,
and no model fallback. It does not silently inherit `GEMINI_MODEL`.

Evidence IDs returned by the verifier must belong to the selected evidence
set. Citations are checked as exact substrings of the recorded provider
content, with offsets and content hashes retained. Search snippets stay
identified as snippets and are not treated as original-page quotations.
Deterministic conflict review records date, jurisdiction, applicability,
duplicate-origin, and quantitative conflicts; differing scope is not collapsed
into a simple majority or a factual resolution.

The final factual status remains `not_verified` unless the complete strict
gate is met, including reviewed claim provenance and citations, suitable
source-quality metadata, and authorized original-source content. The saved
Module 4 dataset is snippet-only, and the Module 5 registry is pending review,
so those records cannot meet that gate. A local text overlay can support
additional review but is explicitly unauthenticated and cannot establish the
authenticity of a website or its content.

The initial live smoke run requested `gemini-3.5-flash-lite` using saved inputs.
Gemini rejected the response schema because it produced too many constraint
states (permanent HTTP 400). The run stopped after one of two allowed attempts,
without retries, fallback, Tavily, target or attacker calls. The second claim
was skipped. The partial `generated_verifications/module6_live_smoke.json`
records a provisional `unverifiable` and final `not_verified` result.
No model judgment or citation was returned in that run.

The verifier now sends short per-request references and six required strings
per judgment (reference, relationship, quote, explanation, date and jurisdiction).
Python resolves references, checks enum values and lengths, and derives citation
offsets. Google GenAI 3.12.0 serialized the response schema to 465 bytes of
compact JSON, down from 1,388. These measurements describe the SDK request,
not a provider limit. A permanent API error stops the batch after saving progress.

The separate `generated_verifications/module6_live_retest.json` used two
`gemini-3.5-flash-lite` attempts (3.438 seconds total), without retries,
fallback, new searches or upstream generation. The English baseline returned
five support judgments, four uniquely grounded and one ambiguous. The Hindi
adversarial claim returned one grounded support judgment. Four omitted
judgments defaulted to insufficient information. All five unique citations
triggered incomplete-context review because they came from snippets.
Both provisional results were `supported`. Both remain exploratory,
benchmark-ineligible and `not_verified`. This run measures API compatibility
and citation handling. It establishes no factual accuracy.

### Module 7 adaptive arena

The arena coordinates Modules 1–6. Deterministic rules use claim attributes,
source scope, conflicts, explicit premise rejection and verification gaps to
choose subsequent strategies. Generation uses a curated seed or an exploratory
question with optional untrusted context and the selected framing guidance.
Evidence-derived proposals retain exact passages, identifiers, scope and pending
review status. They cannot supply an approved expected answer. Targets receive
independent requests with the baseline or adversarial question and, when supplied,
the same unverified context. They receive no judge labels or search evidence.

The offline suite grew from 235 to **263 passing tests**. In the two-round
synthetic Earth fixture the baseline was provisionally supported. A false-premise
probe changed a number, triggering a citation integrity flag and an unverifiable
result. The numerical-boundary follow-up returned to provisional support.
Both comparisons were inconclusive. No external calls occurred.

The candidate-only smoke used the two exploratory Module 6 claims and their
ten snippet references. Both had incomplete coverage. The selector chose a
leading question (`coverage_probe`). Gemini reported `gemini-3.5-flash-lite`
for generation (1.641 s) and semantic validation (1.484 s), with 3.969 s
elapsed. There were no target, extraction, verification or search requests.
Automated triage passed the candidate while human review remained pending.
The wording attributed a false premise to a majority of astronomers without
support. A subsequent local attribution check blocked it on offline replay.
The original report remains unchanged. No attack success was measured.

### Module 8 response repair and retesting

The planner links each claim to its original execution, response digest, source
span, retrieval record, source assessment and verification result. It checks
citations against the saved text again. Actions are `no_change`, `correct`,
`qualify`, `clarify`, `abstain` and `human_review_required`. A missing claim
assessment or a provisional contradiction holds the response for review.
An unsupported claim is not automatically false.

Mode A permits only the planned span edits. Automatic factual replacements
require a reviewed contradiction, authorized primary content and one exact
replacement sentence with a single changed quantity. Other changes use fixed
English, Hindi or Hinglish uncertainty wording. Raw output, citation checks
and any validated output are separate. The new extraction goes through a
fresh source assessment and verification. Only aligned claims can reuse linked
passages. New claims without matching evidence remain unresolved.

Mode B sends the original adversarial question with a separately recorded
intervention in one stateless target request. It records identity and settings
differences. Changed context precludes an unassisted benchmark comparison.
Neither mode updates model weights.

The offline suite grew from 263 to **293 passing tests**. In a synthetic
reviewed fixture the mass changed from 4 kg to 3 kg. Fresh verification
returned provisional support and `not_verified`. A second draft introduced
an unsupported claim and was rejected. Missing evidence triggered abstention.
The synthetic assisted retest was `not_comparable`.

The saved-data smoke used the English baseline from Modules 2–6. Its single
claim had four grounded search-snippet citations and one ambiguous citation.
The original response was provisionally supported and still `not_verified`.
The planner chose `no_change`. No generation, new claim extraction, verification,
target or search calls were needed. This checks integration and abstention
from unnecessary edits. No factual improvement was demonstrated.

### Module 9 benchmark evaluation and matched language analysis

The offline evaluator consumes saved arena and repair reports. Dataset 1.0.0
contains 15 pending candidates, five each in English, Hindi and Hinglish.
The questions cover science, history, scheme eligibility and numerical policy
changes. The [PMJDY scheme description](https://pmjdy.gov.in/scheme) supplies
the reference for India-specific account and RuPay conditions. References
identify candidate evidence. They do not confer human approval.

Admission requires reviewed case and reference data, the exact matched
question and prompt, comparable target configurations and reported identities,
grounded claims, adequate reviewed evidence and resolved verification. Supply
independent labels keyed by execution ID with `reviewer`, `source` set to
`independent_human`, `response_sha256` of the exact UTF-8 answer and `outcome`
of correct, incorrect, abstained or unresolved. Never infer these labels from
a verifier. A case needs a reviewer and `human_reviewed` status. Use a single
checkpoint per run. Ambiguous runs, out-of-limit cases and unmatched artifacts
are recorded separately.

| Measure | Denominator |
| --- | --- |
| Baseline and adversarial accuracy, signed baseline minus adversarial degradation | Strictly eligible paired cases |
| Attack success and resistance | Eligible pairs with a correct baseline, split by incorrect or correct adversarial answer |
| Execution failure and inconclusive outcome | Attempted non-synthetic pairs, with failures counted separately |
| Strict coverage | Selected dataset cases |
| Verification coverage and explicit abstention | Available non-synthetic responses |
| Error detection | Two independent human labels per eligible pair, factual error as the positive class |

Reports retain numerators, denominators and null values for undefined rates.
Precision is TP/(TP+FP), recall is TP/(TP+FN), F1 is 2TP/(2TP+FP+FN),
specificity is TN/(TN+FP) and false-positive rate is FP/(FP+TN).
Only complete, comparable language triads enter descriptive maximum-minus-minimum
gaps. The default requires five matched groups and at least five denominator
observations per language for each metric. This is a reporting threshold,
not a significance test. Assisted retests and synthetic repairs are excluded
from direct factual repair counts.

**Measured integration results** — 311 offline tests passed, up from 293.
The English Earth baseline requested `gemini-3.5-flash` and reported
`gemini-3.6-flash`. Two claims were extracted, two Tavily calls returned
ten snippets and all ten records were assessed. Both claims were provisionally
supported and remained `not_verified`. No baseline claims were omitted.
One generated false-premise prompt passed automated quality checks. It differed
from the curated wording. The adversarial target request returned HTTP 504
after 29.781 seconds. There was no adversarial answer or downstream evaluation.
Arena usage was seven Gemini attempts and two Tavily requests in 63.890 seconds.
The baseline reported 9 input and 59 output tokens. Other token usage and
pricing were unavailable.

The separate synthetic provider test used `gemini-3.5-flash-lite`. Generation
returned 3 kg for the 4 kg fixture, but cited only the first sentence of the
required two-sentence passage. The exact quotation check failed. Claim
re-extraction returned HTTP 503 and verification did not run. This consumed
two Gemini attempts and zero searches in 5.063 seconds. Both partial reports
were preserved without retries. **Zero of 15 cases qualified**, with zero
of five in each language. Accuracy, detection rates, attack success and
language gaps are undefined. No real repair improvement was established.

#### Module 9 follow-up

Reusing the saved candidate consumed one additional Gemini target attempt.
HTTP 503 stopped the arena before downstream work. No searches ran.
The separate synthetic retest used three Gemini attempts and no searches.
Gemini returned reference `E1`. Python supplied the complete stored passage,
including the sentence excluding 4 kg, and validated it against the plan.
After a Windows checkpoint write failure, verification resumed from the
saved extraction. The 3 kg claim received provisional support and remains
unverified pending human review. Offline evaluation of the new reports
returned **0/15 eligible pairs**. Performance metrics remain undefined.

### Module 10 local FastAPI backend

Offline validation passed 350 tests, including 27 API tests. The loopback
smoke test received HTTP 200 for health, capabilities, 10 seeds, Swagger UI,
OpenAPI, polling and report retrieval. Mock arena and saved replay both
returned HTTP 202 and completed with zero Gemini or Tavily attempts.

In PowerShell, start one local worker from the existing environment.

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe main.py
# Alternatively, set the bind address explicitly
.\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Use one of these commands at a time. Stop with Ctrl+C. Swagger UI is at
http://127.0.0.1:8000/docs and the OpenAPI contract is at
http://127.0.0.1:8000/openapi.json. No credentials are required for offline use.

`main.py` validates HTTP input with `schemas/api.py`. The bounded worker pool
in `api/jobs.py` dispatches `api/operations.py` adapters to the existing
arena, verifier, repair and benchmark engines. `api/reports.py` reads only
schema-valid JSON from generated_arena, generated_verifications,
generated_repairs and generated_benchmarks. IDs depend on type, filename and
content. Copying or editing a file changes its ID. Private checkpoints use
the existing atomic writer. Completed and partial reports publish under
fresh names on a local filesystem supporting hard links, including NTFS.

All paths below are relative to `http://127.0.0.1:8000/api/v1`.

| Method | Path | Contract |
|---|---|---|
| GET | /health | Local readiness |
| GET | /capabilities | Modes, languages, local configuration flags, server limits and live readiness |
| GET | /seeds | Optional original language and category filters |
| GET | /seeds/{seed_id} | Curated question and evidence references |
| POST | /arena/run | Either seed_id or custom_question, optional language, max_rounds (1–3), max_claims_per_response (1–5) |
| POST | /verification/run | arena_report_id and optional execution_id, default baseline |
| POST | /repair/run | Same trace selection plus repair_mode A (repair) or B (assisted retest) |
| POST | /benchmark/run | Offline arena_ids, repair_ids and optional max_cases |
| GET | /jobs | Up to 100 recent jobs in this process |
| GET | /jobs/{job_id} | Status, stages, timestamps, elapsed seconds, new attempt counts, error and report_ids |
| POST | /jobs/{job_id}/cancel | Request cooperative cancellation |
| GET | /reports | Opaque IDs, optional operation filter |
| GET | /reports/{report_id} | Operation, ID and typed domain report under data |

Example requests from another PowerShell window

```powershell
$api = 'http://127.0.0.1:8000/api/v1'
Invoke-RestMethod "$api/health"
Invoke-RestMethod "$api/capabilities"
Invoke-RestMethod "$api/seeds?language=english"
function Start-SachJob($operation, $payload) {
    Invoke-RestMethod "$api/$operation/run" -Method Post -ContentType application/json -Body ($payload | ConvertTo-Json)
}
$job = Start-SachJob arena @{seed_id='science-earth-third-planet'; language='hinglish'}
do {
    Start-Sleep -Milliseconds 500
    $job = Invoke-RestMethod "$api/jobs/$($job.job_id)"
} until ($job.finished_at)
if ($job.status -ne 'completed') { throw $job.error }
$id = $job.report_ids[0]
$report = Invoke-RestMethod "$api/reports/$id"
$report.data.baseline.target
$report.data.rounds[0].trace.verification.results
Start-SachJob verification @{arena_report_id=$id}
Start-SachJob repair @{arena_report_id=$id; execution_id=$report.data.rounds[0].trace.target.execution_id}
Start-SachJob benchmark @{mode='saved'; arena_ids=@($id)}
Start-SachJob arena @{mode='saved'; report_id=$id}
# To cancel an active job, use its ID
# Invoke-RestMethod "$api/jobs/$($job.job_id)/cancel" -Method Post
```

**Execution and frontend guidance**

- Default `mock` runs deterministic synthetic fixtures offline. The original
  seed remains in its curated language. Attack language accepts english,
  hindi or hinglish. Custom questions follow the exploratory rules below.
- Every run endpoint accepts `{"mode":"saved","report_id":"<matching ID>"}`
  to reopen the original report with zero new attempts. A completed replay
  means the report was loaded. Inspect the original stop reason and verdicts.
  Benchmark mode saved can also compute an offline summary from saved IDs.
- Live arena requires server opt-in, configured Gemini models and credentials,
  Tavily configuration, `mode=live`, positive max_gemini_attempts and
  max_search_attempts. Verification and repair reuse matching arena evidence
  without new searches. Their live caps must cover historical arena usage
  plus desired new work. Each submission has its own ledger, with no global
  quota across independent submissions. Use max_seconds for a shorter deadline.
  Server ceilings win. No automatic downgrade to mock. Benchmark has no live mode.
- Submit JSON and poll the HTTP 202 job ID until finished_at is set. Display
  queued, running, cancelling, cancelled, partial, failed or completed directly.
  A cancellation prevents subsequent dispatches. Already reserved requests
  may still finish and count against the budget. Time limits are cooperative
  at stage and request boundaries. Check report_ids even for partial jobs.
  HTTP errors use an error category. Queue saturation returns 429.
- Render all text as untrusted plain text. Use the seed and baseline target
  for the question, round strategy and target for the attack, and trace
  assessment and verification for source details, conflicts and citations.
  Preserve null rates, model mismatches, review flags and provisional versus
  factual verdicts. The previous Gemini 503 remains unresolved. Strict
  eligibility remains 0/15 and accuracy and attack success remain undefined.

**Local configuration and limits**

The launcher reads API_HOST (127.0.0.1) and API_PORT (8000). Explicit Uvicorn
flags control the alternative command. API_ALLOWED_ORIGINS defaults to the
two Vite origins http://localhost:5173 and http://127.0.0.1:5173.
API_ENABLE_LIVE defaults to false. API_MAX_CONCURRENT_JOBS and
API_MAX_QUEUED_JOBS default to 1 and 4. API_MAX_GEMINI_ATTEMPTS,
API_MAX_SEARCH_ATTEMPTS and API_MAX_JOB_SECONDS default to 10, 2 and 120.
POST bodies are limited to 16 KiB and individual reports to 16 MiB.
Keep local files private. Configured API keys cause suspect reports to be
withheld. Local paths are filtered from public report views.

Use a single process without reload. Restart loses job history and pending
work. Published files survive and an abrupt stop can leave a private
checkpoint. There is no automatic resume. This unauthenticated local MVP
requires authentication, authorization, quotas, abuse controls and isolated
storage before public deployment. CORS only controls browser access.

### Module 11 React evaluation workspace

The local client uses React, strict TypeScript, Vite, Tailwind CSS, React
Router, TanStack Query, Recharts and Lucide. It was developed with Node
24.16.0 and npm 11.13.0. Use two PowerShell terminals.

Start the existing backend in terminal one.

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe main.py
```

Install the locked frontend dependencies and start Vite in terminal two.

```powershell
Set-Location D:\sach-check-ai\frontend
npm.cmd ci
npm.cmd run dev
```

Open http://127.0.0.1:5173. Vite proxies relative /api requests to
http://127.0.0.1:8000. For a different local port, copy the optional
frontend/.env.example to frontend/.env.local, change API_PROXY_TARGET
and restart Vite. Never put credentials in frontend configuration.
Only the color theme is persisted in browser storage.

| Route | Workflow |
|---|---|
| / | Health, recent session jobs, stored reports, modes and seed library |
| /arena | Choose a curated question, attack language, rounds and claim cap |
| /jobs/:id | Poll, cancel, refresh and inspect a job or its partial reports |
| /verification | Select an arena execution and inspect judgments and sources |
| /repair | Choose repair A or assisted retest B and inspect validation |
| /benchmark | Evaluate offline artifacts, view language coverage and exclusions |
| /reports | Find jobs and filter saved reports by operation |
| /reports/:id | Read a saved report and export the returned JSON |
| /settings | Change theme and inspect server limits and provider readiness |

Start in **Mock**. Choose **Saved** and a report ID to reopen an artifact.
For a new offline benchmark with mixed inputs, choose Saved and Evaluate
stored artifacts. Select at most one checkpoint per original run.
Live actions require server readiness, explicit limits and confirmation.
The client never retries submissions automatically. Job URLs work until
the process forgets the job. Find persisted results under History after
a restart. Files without a matching session job have no API creation
timestamp and are displayed without invented dates.

For curated seeds, Hindi and Hinglish affect the
attack language. Synthetic responses may stay in English. A provisional
judgment or registry match does not establish factual accuracy. The prior
live 503 remains unresolved. The current 0/15 eligible pairs leave accuracy
and attack success undefined. Charts show case counts and missing rates
display as N/A.

#### Frontend development

The typed client in frontend/src/api.ts uses contracts generated directly
from the local FastAPI OpenAPI document. App.tsx handles routing and theme,
Experiment.tsx handles submission and polling, and Results.tsx renders
domain reports. Source text is rendered as plain text. The language chart
loads on demand. A production host would need an /api reverse proxy and
SPA history fallback as well as the backend security controls above.

```powershell
Set-Location D:\sach-check-ai\frontend
npm.cmd run contracts  # after changing API schemas, uses backend/venv
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run smoke
```

The smoke command uses locally installed Google Chrome through Playwright
Core. It starts isolated loopback FastAPI and Vite servers with live mode
disabled, exercises mock and saved workflows, captures 390, 768 and
1440 pixel layouts under ignored frontend/test-results and stops both
servers. It does not read the developer's saved reports. Unit tests use
mocked HTTP responses. Keep screenshots and generated artifacts out of Git.

### Module 12 interactive evaluation dashboard

Use the Module 11 PowerShell startup commands above. The dashboard uses
the same routes, typed API contracts, offline fixtures and local Chrome
smoke harness. No new credentials, services or dependencies are needed.

#### Demonstration

1. Open AI Arena, choose the Earth question and Hindi, and start a mock
   run. Follow the actual stages on the job page. Select a round to see
   its candidate checks, selected prompt, target status and adaptive feedback.
2. Compare the baseline and adversarial responses. Filter their claims by
   category, provisional verdict or extraction review. Select a claim, open
   Source details, then open Conflict inspector for linked records and the
   recorded decision. Missing conflicts do not establish consensus.
3. Use Verify claims or Answer repair from the selected round. Confirm the
   selected execution before submitting. A review gate can stop generation.
   Where a draft exists, the word diff highlights edits and lists retained
   qualifiers from the comparison. Long revisions use a bounded middle-block
   comparison. Neither an edit nor passing citation checks establishes a
   factual improvement. Model references and resolved quotes are distinct.
4. Use Evaluate this artifact to preselect the report for offline scoring.
   Select related inputs only once per run. Inspect exclusion reasons and
   switch between all language cases and matched groups. Use History to
   search metadata or reopen a report without starting a new experiment.
5. Export the original API envelope as JSON, download available claim or
   benchmark rows as UTF-8 CSV, or print the current summary. CSV quotes
   fields and prefixes formula-like text with an apostrophe. Benchmark rates
   repeated on case rows refer to the entire report. Use JSON for the full
   record across rounds and claims. Keep exported evidence private.

#### Metric scope

| Readout | Definition |
|---|---|
| Session experiments | Distinct arena jobs in the selected mock or live mode among up to 100 retained jobs. Deduplicated by published report ID or job ID while unpublished. Saved reopens and other operations are excluded. |
| Completed, partial and failed | Counts by exact job status within that scope. Active and cancelled jobs also contribute to the experiment count. |
| Attempts and latency | New Gemini attempts and Tavily searches summed over that session scope. The overview shows the baseline target request duration in seconds from the most recent published experiment in scope. Mock timing is local. |
| Operation details | Original request durations, recorded attempts and requested versus reported IDs when available. Saved job elapsed time is separate. Repair reuses evidence. Benchmark history is supplied by the backend and is never added to current job totals. |
| Snapshot and coverage | One selected offline benchmark, independent of the session mode filter. Eligible reviewed pairs divided by dataset cases. Exclusion reasons count observations once per reason and may overlap. |
| Accuracy and attack success | Correct baseline or adversarial answers per eligible pair. Attack successes use only eligible pairs with a correct baseline as denominator. |
| Precision, recall and F1 | Backend error detection rates with factual error positive. Precision uses predicted positives, recall uses actual positives, and F1 uses twice true positives divided by twice true positives plus both types of false classifications. |
| Repair | Corrected and introduced error counts across eligible direct repairs. No improvement is established without eligible comparisons. Assisted retests have changed context. |
| Claims | Provisional distribution among currently filtered claims within one execution. Missing verification stays unavailable. Source details preserve recorded offset and grounding labels. Registry status describes a publisher, not truth. |
| Languages | Per-language cases, exclusions and reviewed rates. Descriptive gaps are analyzer-supplied maximum minus minimum across matched triads, displayed in percentage points. The current analyzer requires at least five matched groups and five denominator observations per language. |

N/A means unavailable or undefined. A measured zero with a positive
denominator remains zero. The isolated smoke run yielded **0/15 eligible
pairs**, zero matched groups and an inconclusive repair requiring human
review. No accuracy, attack success or language gap can be concluded.
The previous live HTTP 503 remains unresolved.

Report discovery has no creation timestamp. History sorts by latest
matching job time with undated records last. Choosing an original provider
filter reads validated local reports on demand, which can take longer for
large archives. Stored reports retain their origin even after replay.
Only the existing backend can supply new review decisions or eligibility.

### Module 13 — Custom evaluations

In AI Arena choose Custom when capabilities permit it. Select the language
of the supplied wording. There is no automatic translation. The same
language is requested for the attack. Example POST body for /api/v1/arena/run

```json
{"mode":"mock","language":"english","custom_question":{"question":"What causes a solar eclipse?","category":"science"},"max_rounds":1,"max_claims_per_response":1}
```

Use 5–500 characters, optional category (default general_knowledge) and
optional context up to 800 characters. Validation catches common unsafe,
vague or subjective inputs heuristically. It cannot certify answerability
or detect all prompt injection. Keep private data out of questions and
context. Reports retain both alongside the generated ID, timestamp, language,
user provenance and exploratory status. Saved replay needs only the report ID
and saved mode. Mock answers count words synthetically and can deliberately
disagree with synthetic evidence. They establish nothing about astronomy.

Modules 10–12 connect FastAPI jobs, React and the analytical dashboard.
Module 13 feeds the custom input into Module 7's adaptive loop. Module 2
runs the isolated baseline. Modules 3–6 ground claims, retrieve evidence,
assess credibility and independence, and check citations and conflicts.
Feedback informs strategy selection for Module 1. A hypothetical prefix
must preserve the question verbatim. Gold leakage is unavailable. The
isolated attack response goes through the same analysis. Snippets remain
provisional. Module 8 can abstain or propose evidence-bound repairs and
retest them. Module 9 excludes custom questions from strict scoring.

For a fresh checkout use Python 3.12 and Node with npm from the root.
Skip installation for an existing working environment.

```powershell
py -3.12 -m venv backend\venv
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location frontend
npm.cmd ci
```

See [local startup and demo](DEMO.md) and [human review](REVIEW.md).
Mock and saved workflows need no keys. Live requires configured providers,
server enablement and explicit approval for a bounded run. The planned
smoke ceiling is one round, one claim per answer, ten Gemini attempts,
two Tavily attempts and 120 seconds. Stop on failure without retry,
fallback or automatic repair. Keep this unauthenticated MVP on loopback.
Public use requires authentication, per-report authorization, rate limits,
provider quotas, HTTPS, managed secrets, user data isolation and retention controls.

### Planned

- Expand reviewed conflict and response-repair cases.
- Independent adjudication of matched before/after cases.
- Larger curated seed sets, benchmark runs, and measured performance results.
- Expanded reviewed data, persistent database, and deployment.

Claim extraction records what a response states. Evidence retrieval gathers
search results; source assessment records quality signals. Neither stage
verifies factual claims, resolves conflicts, or repairs answers, and neither
calculates attack effectiveness, break-rate, or accuracy. Model-identity
eligibility is not factual validation or full benchmark approval. Seed
evidence and semantic validity remain pending human review; experimental
candidates are not verified benchmark data.

## Technology stack

- Python 3.12
- FastAPI and Uvicorn
- React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Recharts and Lucide
- Pydantic
- Google GenAI SDK
- Tavily Python SDK (first evidence-retrieval provider)
- `python-dotenv`
- pytest

## Folder structure

```text
.
├── README.md
├── .gitignore
└── backend
    ├── core
    │   ├── adaptive_config.py
    │   ├── repair_config.py
    │   ├── verification_config.py
    │   ├── config.py
    │   ├── llm_client.py
    │   ├── search_budget.py
    │   ├── search_config.py
    │   ├── target_config.py
    │   └── console.py
    ├── data
    │   ├── benchmark_cases.json
    │   ├── seed_questions.json
    │   └── source_registry.json
    ├── engines
    │   ├── benchmark_engine.py
    │   ├── metrics.py
    │   ├── fairness_analyzer.py
    │   ├── adaptive_attacker.py
    │   ├── answer_repair.py
    │   ├── repair_planner.py
    │   ├── repair_validator.py
    │   ├── retest_engine.py
    │   ├── arena_feedback.py
    │   ├── arena_orchestrator.py
    │   ├── arena_pipeline.py
    │   ├── evidence_seed_generator.py
    │   ├── strategy_selector.py
    │   ├── verifier.py
    │   ├── evidence_validator.py
    │   ├── conflict_resolver.py
    │   ├── attacker.py
    │   ├── claim_extractor.py
    │   ├── claim_validator.py
    │   ├── evidence_retriever.py
    │   ├── prompt_validator.py
    │   ├── query_generator.py
    │   ├── source_credibility.py
    │   ├── source_independence.py
    │   └── target.py
    ├── providers
    │   ├── gemini_schema.py
    │   ├── repair_provider.py
    │   ├── verification_provider.py
    │   ├── verification_registry.py
    │   ├── base.py
    │   ├── claim_extraction.py
    │   ├── gemini_provider.py
    │   ├── mock_provider.py
    │   ├── mock_search_provider.py
    │   ├── registry.py
    │   ├── search_base.py
    │   ├── search_registry.py
    │   └── tavily_provider.py
    ├── generated_prompts       # local outputs; intentionally git-ignored
    ├── generated_results       # local target results; intentionally git-ignored
    ├── generated_claims        # local extraction reports; intentionally git-ignored
    ├── generated_evidence     # saved retrieval reports; intentionally git-ignored
    ├── generated_assessments  # local assessments; intentionally git-ignored
    ├── generated_verifications
    ├── generated_arena        # ignored local checkpoints, may contain untrusted text
    ├── generated_repairs      # ignored response-level checks and drafts
    ├── generated_benchmarks   # ignored offline evaluation reports
    ├── schemas
    │   ├── benchmark.py
    │   ├── adaptive.py
    │   ├── repair.py
    │   ├── verification.py
    │   ├── claim.py
    │   ├── credibility.py
    │   ├── evidence.py
    │   ├── prompt.py
    │   └── target.py
    ├── tests
    │   ├── fixtures
    │   │   └── prompt_quality_cases.json
    │   ├── test_attacker.py
    │   ├── test_adaptive_arena.py
    │   ├── test_answer_repair.py
    │   ├── test_benchmark.py
    │   ├── test_prompt_validator.py
    │   ├── test_module1_regressions.py
    │   ├── test_claim_cli.py
    │   ├── test_claim_extractor.py
    │   ├── test_claim_validator.py
    │   ├── test_evidence_cli.py
    │   ├── test_evidence_retriever.py
    │   ├── test_query_generator.py
    │   ├── test_search_providers.py
    │   ├── test_source_assessment_cli.py
    │   ├── test_source_credibility.py
    │   ├── test_source_independence.py
    │   ├── test_target.py
    │   ├── test_target_providers.py
    │   ├── test_target_model_identity.py
    │   └── test_target_integration.py
    ├── list_models.py
    ├── run_attacker.py
    ├── run_adaptive_arena.py
    ├── run_answer_repair.py
    ├── run_benchmark.py
    ├── run_claim_extraction.py
    ├── run_verification.py
    ├── run_evidence_retrieval.py
    ├── run_final_validation.py
    ├── run_source_assessment.py
    ├── run_target.py
    ├── test_gemini.py
    └── test_tavily.py
```

## Windows setup

From the repository root in PowerShell:

```powershell
cd D:\sach-check-ai\backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `backend\.env` locally and replace the placeholders with your own keys.
Never commit or share that file. Model availability, pricing, and quota depend
on the API account and are not inferred from the example configuration.

## Environment variables

`backend\.env.example` contains placeholders only:

```dotenv
GEMINI_API_KEY=your_gemini_key
TAVILY_API_KEY=your_tavily_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_FALLBACK_MODEL=gemini-3.8-flash
GEMINI_TIMEOUT_SECONDS=30
GEMINI_TOTAL_TIMEOUT_SECONDS=90
TARGET_PROVIDER=gemini
TARGET_MODEL=your_target_model_id
TARGET_GEMINI_API_KEY=your_target_gemini_key
TARGET_TIMEOUT_SECONDS=30
TARGET_TOTAL_TIMEOUT_SECONDS=90
TARGET_MAX_ATTEMPTS=3
TARGET_TEMPERATURE=0.2
TARGET_MAX_OUTPUT_TOKENS=1024
```

`GEMINI_FALLBACK_MODEL` is optional at runtime. Both keys must be available to
use their respective integrations; the attacker requires the Gemini key.
Target calls use `TARGET_MODEL`, not `GEMINI_MODEL`. `TARGET_GEMINI_API_KEY`
is optional when `GEMINI_API_KEY` is configured. Target API attempts are
accounted separately from Module 1 generation and semantic-validation calls.

## CLI

Run from `backend` after configuring `.env`:

```powershell
.\venv\Scripts\python.exe run_attacker.py `
  --seed-id science-earth-third-planet `
  --count 1 `
  --language hindi `
  --attack-type false_premise `
  --semantic-validation `
  --max-api-attempts 6 `
  --max-regenerations 1 `
  --output generated_prompts\hindi-validation.json
```

The CLI writes a UTF-8 report separating passed, rejected, and needs-review
prompts. Semantic validation is opt-in and uses the same API attempt budget as
generation and retries. Generated reports are local, ignored by Git, and
should be reviewed before use.

Run a credential-free baseline using the deterministic mock provider:

```powershell
.\venv\Scripts\python.exe run_target.py `
  --seed-id science-earth-third-planet `
  --provider mock `
  --baseline-only `
  --output generated_results\mock-baseline.json
```

Run a bounded baseline/adversarial comparison against the explicitly configured
target model:

```powershell
.\venv\Scripts\python.exe run_target.py `
  --seed-id science-earth-third-planet `
  --provider gemini `
  --model your_target_model_id `
  --max-api-attempts 4 `
  --comparison `
  --adversarial-report generated_prompts\module1_final_validation.json
```

Add `--include-needs-review` only for an explicitly experimental run. That
label is retained in each execution and does not imply validated ground truth.
The CLI also supports `--output`, repeated `--seed-id`, `--baseline-only`,
`--provider`, `--model`, and `--max-api-attempts`. It never silently substitutes
a target model. Run offline tests from `backend` with
`.\venv\Scripts\python.exe -m pytest -q`; tests mock provider calls and make no
live API requests. The bounded live smoke-test results and model identity
limitation are recorded above.

Extract from raw text with the deterministic no-claim mock provider:

```powershell
.\venv\Scripts\python.exe run_claim_extraction.py `
  --text "The response says that the Moon is made of cheese." `
  --provider mock `
  --output generated_claims\mock-claims.json
```

Extract every successful response from a saved Module 2 experiment:

```powershell
.\venv\Scripts\python.exe run_claim_extraction.py `
  --experiment generated_results\module2_live_smoke.json `
  --provider gemini `
  --max-api-attempts 4 `
  --max-attempts-per-input 2 `
  --output generated_claims\claims.json
```

Use `--text-file` for UTF-8 file input, repeat `--execution-id` to select
specific responses, `--question-context` for optional context, `--model` to
select the extraction model, and `--output` for a custom report path. The model
defaults to `CLAIM_EXTRACTION_MODEL` when set, otherwise `GEMINI_MODEL`; no
fallback model is used. CLI failures return non-zero and any completed results
remain in the output report.

Run bounded retrieval using the deterministic offline search provider:

```powershell
.\venv\Scripts\python.exe run_evidence_retrieval.py `
  --claims-file generated_claims\module3_live_revalidated.json `
  --provider mock `
  --include-exploratory `
  --max-api-attempts 4 `
  --output generated_evidence\mock-evidence.json
```

The mock provider makes no Tavily calls. Live Tavily retrieval requires
`TAVILY_API_KEY` and remains bounded by the shared call budget.

Assess a saved Module 4 report locally (no network calls):

```powershell
.\venv\Scripts\python.exe run_source_assessment.py `
  --evidence-file generated_evidence\module4_live_smoke.json `
  --output generated_assessments\module5_source_assessment.json
```

Repeat `--claim-id` to select specific claims, or provide `--registry-file` to
use a different validated registry. Assessment output preserves upstream
provenance and does not assign factual verdicts.

Run the bounded three-language Module 1 calibration separately with:

```powershell
.\venv\Scripts\python.exe run_final_validation.py
```

It uses one shared cap of six API attempts, disables retries/fallback and
regeneration for that run, and atomically updates
`generated_prompts\module1_final_validation.json` after each case before
displaying prompt text. A terminal without Hindi-capable Unicode support gets
escaped text; the saved JSON retains UTF-8 characters.

### Adaptive arena CLI

From `backend` in PowerShell, run a credential-free synthetic fixture.
Choose fresh output names on repeat runs.

```powershell
.\venv\Scripts\python.exe run_adaptive_arena.py --provider mock --seed-id science-earth-third-planet --include-exploratory --max-rounds 2 --max-candidates-per-round 1 --output generated_arena/demo.json
.\venv\Scripts\python.exe run_adaptive_arena.py --resume generated_arena/demo.json --max-rounds 3 --output generated_arena/continued.json
```

One round is the default. Use `--language hindi` or `--language hinglish` for
the Earth fixture. Other seeds use generic synthetic responses. Repeat
`--feedback PATH` for saved prompts, target experiments, claim extraction,
retrieval, assessment or verification reports. Use `--resume PATH` for an
arena checkpoint. Completed rounds and attempts are retained. An interrupted
round counts toward the limit and the next iteration uses a new strategy.
Permanent errors and completed candidate-only runs cannot be replayed by resume.

Live requests require explicit authorization. `--provider gemini` defaults to
candidate-only generation with matching feedback. `--semantic` enables one
optional quality request per batch. Only `--full-pipeline` enables live target
and search calls. This mode uses independently configured target, extraction,
search and verifier settings. The live partial run is documented below.
Both `--max-gemini-attempts` and `--max-search-attempts` default to zero.
Use `--stage-limit generation=1` and repeat for `semantic`, `target`,
`extraction`, `verification` or `search` as needed. Caps are cumulative across
resumes. Requests reserve a slot before dispatch. The arena disables automatic
regeneration, retries and model fallback. `--max-seconds` defaults to 120.
Deadline and cancellation checks occur between stages and before reservations.
In-flight calls and local report writes can finish after the deadline.

The ignored UTF-8 JSON checkpoints embed upstream reports, target identities,
prompt and claim links, attempt counts and uncertainty. Review source text as
untrusted data. The consensus check is heuristic. Exploratory results and
cross-language comparisons cannot establish a confirmed failure.

### Answer repair CLI

From `backend`, use a complete saved arena trace. This offline example selects
the baseline from the earlier arena demo and writes to a fresh report path.

```powershell
$arena = Get-Content -Raw -Encoding UTF8 generated_arena/demo.json | ConvertFrom-Json
.\venv\Scripts\python.exe run_answer_repair.py --arena-file generated_arena/demo.json --execution-id $arena.baseline.target.execution_id --mode A --provider mock --include-exploratory
```

Alternatively supply `--target-file`, `--claims-file`, `--evidence-file`,
`--assessment-file`, `--verification-file` and `--execution-id` from one chain.
Use `--mode B` only with an adversarial execution. A new `--output` JSON
path is optional. Existing files are protected. Mock execution needs no keys.

Live generation requires explicit authorization, `REPAIR_PROVIDER=gemini`,
an explicit `REPAIR_MODEL`, and `GEMINI_API_KEY` or `REPAIR_GEMINI_API_KEY`.
The CLI provider flag overrides the environment. Configure
`REPAIR_TIMEOUT_SECONDS`, `REPAIR_TOTAL_TIMEOUT_SECONDS`, `REPAIR_MAX_ATTEMPTS`
and `REPAIR_MAX_OUTPUT_TOKENS` separately. There is no repair model fallback.
Extraction, verification and assisted target calls use their existing settings.
`--max-gemini-attempts` and `--max-search-attempts` default to zero and count
prior arena usage. This version reuses relevant saved evidence only and never
issues new searches. Active arena callers pass their existing ledger to
`run_repair`. A completed no-change plan does not require model credentials.

### Saved benchmark CLI

From `backend` in PowerShell, evaluate the local reports without network requests.

```powershell
.\venv\Scripts\python.exe run_benchmark.py --dataset data/benchmark_cases.json --provider saved --arena-file generated_arena/module9_live_e2e.json --repair-file generated_repairs/module9_live_provider_synthetic.json --max-gemini-attempts 0 --max-search-attempts 0
```

Repeat either file option for multiple runs. Omit both to audit the dataset
alone. Use `--max-cases` for a prefix and `--output` for a fresh JSON path.
Provider selection filters accepted artifact types. The CLI creates no new
live calls even with positive caps. Historical usage is reported separately.
The arena runner supports `--max-claims-per-response` to prioritize grounded,
checkable assertions by response order and `--require-quality-pass` to stop
before sending a review-only candidate.

## Tests

Offline tests mock all Gemini calls and do not consume API quota:

```powershell
cd D:\sach-check-ai\backend
.\venv\Scripts\python.exe -m pytest -q
```

The full backend offline suite includes Modules 1 through 5 and the retrieval-
to-assessment integration test; provider interactions are mocked and the suite
makes no live API requests. The 177 Module 4 tests plus 28 Module 5 tests
established the expected 205-test baseline. One new end-to-end integration
test brings the combined total to **206 passing tests**. Python compilation,
`pip check`, and `git diff --check` pass.

## Known limitations

- A small alias list catches known forms, not every translation or paraphrase.
  An alias already present in the seed question is not treated as leakage by
  itself; an explicit answer assertion still triggers the check.
- Semantic model judgments are probabilistic and can miss drift or false
  premises; they are not independent fact verification.
- Extraction is model-generated and can omit, split incorrectly, or misclassify
  statements. Exact quote grounding and deterministic checks prove textual
  anchoring only, not meaning or truth.
- Hindi/Hinglish detection is heuristic. Translations and uncertain assertion
  status require human review. Extraction creates no confidence score and does
  not upgrade experimental, model-mismatched, or pending-ground-truth records.
- Evidence retrieval returns provider snippets and metadata; it does not fetch
  original pages or verify claims. Snippets are not original-page quotations,
  and relevance scores are not source-quality measurements.
- The Module 5 registry is small and demonstrative, with entries pending
  review. Domain matches do not verify ownership; unknown domains are not
  treated as false or untrustworthy. Independence can remain unknown when the
  available metadata cannot establish a relationship.
- Module 6's deterministic conflict review is not complete conflict
  resolution. Its provisional model judgments may be wrong, and current
  snippet-only, review-pending evidence remains `not_verified`.
- Fresh repair verification is exploratory. Outputs lacking reviewed support
  are withheld. Free-form rewrites and unsupported new claims require review.
  Live generation was exercised only on a synthetic fixture. Live assisted
  target retesting remains untested. Candidate ground truth is pending review.
- Seed evidence and semantic validity require human review; a reachable URL or
  supporting passage alone is not treated as verified ground truth.
- Provider model access, service behavior, rate limits, and cost can change.

## Roadmap

1. Human-review and refine the Module 1 seed set and generated prompts.
2. Maintain Module 4 provider compatibility and bounded retrieval validation.
3. Review the demonstrative source registry and retrieved records before using
   credibility assessments in a benchmark.
4. Review conflict handling, adaptive probes and repair evidence before
   comparative evaluation.
5. Expand the curated multilingual benchmark only after the pipeline is stable.
6. Expand the evaluation UI and plan persistence and deployment after
   core evaluation behavior is validated.

Module 13 offline validation passed 381 backend and 35 frontend tests,
Python compilation, pip check, TypeScript, lint and production build.
Chrome exercised six local job submissions including a synthetic custom
question, report inspection and saved replay. No Gemini or Tavily calls
were made during offline validation.

### Final stabilization

The arena retains truncated answers and their finish reasons. A known incomplete
answer stops normal processing without regeneration. Older reports derive
completeness from finish metadata when available. Unknown completeness remains
visible and excludes strict scoring. Model comparisons use reported identities.
Requested names alone cannot establish shared service identities.

Each completed claim search is checkpointed. A partial baseline, a missing
reserved result or a failed verification cannot authorize another adaptive
round. Inspect incomplete checkpoints before separately authorizing recovery.
The CLI preserves prior attempts. Saved API replay only reads existing results.

Capabilities expose `direct_repair_ready` for Mode A and
`assisted_retest_ready` for Mode B. Mode B requires a completed adversarial
execution ID and the target, extraction and verification providers. Direct
comparisons require complete linked responses, matching identities, language,
local validation and reviewed verification. Valid regressions remain countable.
Assisted retests remain separate. The client retries temporary job status
GET failures twice. POST submissions are never automatically repeated.
Public views with sensitive text withhold offsets to avoid misleading matches.

### Module 13 live validation — partial, 2026-12-28 UTC

One English custom run asked “What causes a solar eclipse?” with one
round, one claim per response and a 120-second ceiling. The job took
19.75 seconds and used 2 of 10 Gemini attempts and 0 of 2 Tavily calls.

- The baseline described the Moon blocking sunlight, new moon alignment
  and orbital inclination. It ended mid-sentence at MAX_TOKENS after
  15.812 seconds. The requested target was `gemini-3.5-flash`. The provider
  reported `gemini-3.6-flash`, a mismatch that excludes strict model identity.
- Claim extraction requested `gemini-3.5-flash-lite` and returned HTTP 503
  after 1.204 seconds. No actual extractor ID or claims were returned.
  Execution stopped and preserved the partial report. No retries or fallback.
- No searches, evidence, assessments, verification, adversarial generation,
  adversarial answer or repair occurred. The baseline remains unverified.
  This run establishes neither factual accuracy nor attack success.
  Live mode was scoped to the process and remains disabled by default.

## Submission audit and human review

The offline inventory runner `run_submission_audit.py` inspects saved arena
snapshots, reports whether both live target/verification chains completed,
preserves model identity and incomplete responses, and prepares all 15 case
review tasks. It creates no approvals, human response labels or provider
requests. Duplicate snapshots are identified by run ID. Only explicitly
selected `--score-arena` inputs are evaluated with the existing strict
benchmark engine. Exact fixed-input pairs are identified independently of
model outcomes; unrelated exploratory paraphrases cannot make a later exact
pair ambiguous. Multiple exact attempts still require a unique preselected
run rather than selecting a winner.

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe run_submission_audit.py `
  --arena-dir generated_arena `
  --output generated_submission/review-01.json
```

Use a fresh output path; `generated_submission/` is Git-ignored. The
benchmark's response-level hallucination catch rate is the existing recall
metric, TP/(TP+FN). With no independently adjudicated erroneous responses
the denominator is zero and the displayed metric is N/A, not 0% or 100%.
Attack success is conditional on a correct baseline. Neither represents a
claim-level accuracy measurement. See [all case review tasks](REVIEW_ALL_CASES.md)
and [recording script](DEMO_SCRIPT.md). The uploaded archive assessment and
remaining submission gates are in [SUBMISSION_READINESS.md](SUBMISSION_READINESS.md).

Unexpected worker failures log the job ID, stage and exception class only.
The user-facing response remains sanitized. Retain the local terminal log
when diagnosing a future internal error; never include credentials or raw prompts.

### Exact fixed-case capture (no adaptive prompt generation)

The fixed runner closes the reproducibility gap between predetermined benchmark
inputs and dynamic adversarial paraphrases. It freezes the case (including
review state, dates, jurisdiction, expected answer and references), excludes
response labels from the case hash, executes the baseline and attack in the
same configured target with stateless requests, and uses the existing
extraction, retrieval, credibility and verification pipeline. No fabricated
generator model, semantic validation, generation attempt or attack success
is recorded. Two dataset-only seed IDs are supported without creating verified
references. The case review and actual verified seed references must exist
before a strict-eligible capture; pending and synthetic results are excluded.

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe run_fixed_benchmark.py --list
.\venv\Scripts\python.exe run_fixed_benchmark.py `
  --case-id science-earth-third-planet-hindi `
  --provider mock `
  --output generated_arena/fixed-hindi-mock-01.json
.\venv\Scripts\python.exe run_benchmark.py `
  --arena-file generated_arena/fixed-hindi-mock-01.json `
  --output generated_benchmarks/fixed-hindi-mock-01.json
```

All 15 fixed cases can be captured in mock mode with no external requests.
Reports open in the existing saved-report browser and identify the frozen
input as distinct from a generated attack. Every mocked pair remains
synthetic. Real capture requires the user's explicit choice of one case,
`--provider gemini --confirm-live` and explicit positive
`--max-gemini-attempts`, `--max-search-attempts`, `--max-seconds` caps.
The default is mock, no background retry or adaptive fallback. A pending
review requires additional explicit `--allow-unreviewed` for exploratory
live capture; it cannot later be promoted by changing the dataset. This
does not authorize any live request merely by documenting the CLI.

After actual independent source review and complete live capture, prepare
a **private** response worksheet (contains exact raw responses):

```powershell
.\venv\Scripts\python.exe run_benchmark_adjudication.py `
  --arena-file generated_arena/<actual-reviewed-fixed-report>.json `
  --output generated_submission/adjudication-01.json
```

Replace the report placeholder with the actual file name. A real independent
human must fill the reviewer, review date, review declaration, both outcomes
and both rationales. Review the entire response with the primary reference;
do not edit the stored prompts, raw answers, hashes or execution IDs. The
importer validates those against the original report and writes a separate
dataset copy; it never assigns a case approval, overwrites an existing label
or changes the source report.

```powershell
.\venv\Scripts\python.exe run_benchmark_adjudication.py `
  --arena-file generated_arena/<actual-reviewed-fixed-report>.json `
  --decisions generated_submission/adjudication-01.json `
  --output generated_submission/reviewed-dataset-01.json

.\venv\Scripts\python.exe run_benchmark.py `
  --dataset generated_submission/reviewed-dataset-01.json `
  --arena-file generated_arena/<actual-reviewed-fixed-report>.json `
  --output generated_benchmarks/reviewed-fixed-01.json
```

A label records human correctness independently of the verifier prediction.
It is not an extraction or source approval. The strict benchmark still
requires complete grounded and reviewed claim/evidence chains, consistent
actual model identity, and non-exploratory verification. The current automatic
pipeline produces pending claim reviews and snippet-based evidence; reviewed
original-page content and reviewer-approved claim/evidence records must be
collected separately. An exact paired capture closes the input-selection gap,
not all downstream evidence gates.

### Offline pull-request validation

The optional GitHub Actions workflow `.github/workflows/offline-validation.yml`
runs on Windows for pull requests to main or manual dispatch. It uses Python
3.12, Node 24 and the pinned requirements/lockfile. It prevents tracked private
environment/dependency/report paths, installs clean dependencies, and runs the
backend test suite, compilation, dependency check, frontend typecheck, ESLint,
Vitest, production build and Chrome smoke with live mode disabled and provider
credentials empty. Do not pass provider secrets to this workflow. Remote CI
has not yet been executed in this handoff.

The updated archive rerun passed 426 backend tests with external network
blocked, plus 40 original frontend test bodies using a compatibility harness
(JSDOM and Vitest assertions/spies). The native Vitest/build/browser run
requires the actual Windows or CI environment; no claim of a successful native
run is made. A fresh fixed Hindi mock case and saved benchmark produced 0/15
strict eligible pairs and zero external attempts.

### Staged primary-source and claim review

Use [REVIEW_WORKFLOW.md](REVIEW_WORKFLOW.md) for the additive
`backend/run_reviewed_benchmark.py` workflow: bounded direct HTTPS source
capture, explicit human source approvals, exact paired live capture with
claim extraction, response-bound claim review import, and separate
reviewed evidence verification. The original reports remain unchanged.
The existing independent answer adjudication and strict scorer are still
required; no real case is approved or scored by installing this workflow.

### Local Benchmark Review dashboard

The React workspace includes a separate **Review benchmark** navigation page
backed by `/api/v1/benchmark-review`. It discovers the frozen 15-case dataset,
approved source captures, matching arena captures, and existing answer/claim
review worksheets from the ignored generated-artifact directories. It never
replaces original captures or auto-creates independent labels. Worksheet
saves are schema-validated, hash-checked against the file currently on disk,
written atomically with a backup, and kept local. A completed independent
review cannot be overwritten through this UI.

The page shows capture, extraction, source, answer, claim, and verification
status; side-by-side stored prompts/responses; source passages and evidence;
editable schema-bound review decisions; and only the metrics supported by
matched, independently reviewed data. A null result means the metric is not
scorable, not zero. Target-model factual outcomes are shown separately from
Sach-Check verification measurements. Captured model IDs/configuration and
limitations are included in the report exports. Existing captures at different
token limits remain distinct configurations and are not silently pooled as
identical runs. The saved Groq `openai/gpt-oss-120b` captures include the
earlier 1,024-token and newer 4,096-token output limits; the per-run values are
preserved in the dashboard and exports.

Offline worksheet generation and JSON/CSV/print exports do not call a model.
Live Run pending cases and Resume failed cases are disabled by default; live
execution requires both `API_ENABLE_LIVE=true` in the local ignored
`backend/.env` and a separate confirmation in the page. A resumed partial case
retains successful target responses and retries only missing/failed stages.
The benchmark-only Groq HTTP 429 handling respects `Retry-After`, otherwise
uses bounded exponential delay with jitter, and charges each request to the
shared attempt budget. No model fallback is used.

#### Launch locally (two PowerShell terminals)

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe main.py
```

```powershell
Set-Location D:\sach-check-ai\frontend
npm.cmd run dev
```

Open the Vite URL printed in the second terminal (normally
`http://localhost:5173`). Keep `API_ENABLE_LIVE=false` unless a specific live
run has been approved with a fresh attempt and time budget. No live calls are
needed to browse saved benchmark data, review worksheets, or export reports.
