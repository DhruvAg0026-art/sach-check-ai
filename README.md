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
    R -. later modules .-> T[Target LLM evaluation]
    T -. planned .-> V[Evidence verification]
    V -. planned .-> F[Answer repair]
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
- Failed generation-attempt diagnostics are retained separately from API
  attempt totals. The totals continue to come from the shared attempt budget,
  avoiding duplicate accounting when diagnostics are serialized.
- UTF-8 JSON reporting, Windows-safe Unicode console output, and a fixed-budget
  multilingual validation runner.
- Provisional English, Hindi, and Hinglish regression fixtures under
  `backend/tests/fixtures/`; their labels are test expectations, not human-
  verified ground truth.
- Last Module 1 offline test run: 57 passed (2026-12-27), including the focused
  regressions; no live API requests are made by these tests.
- Gemini and Tavily connectivity smoke-test scripts. Tavily is not yet wired
  into evidence verification.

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

### Planned

- Target LLM adapter and adversarial evaluation runner.
- Independent evidence retrieval and claim verification.
- Answer-repair engine and before/after evaluation.
- Larger curated seed sets, benchmark runs, and measured performance results.
- User interface, persistent database, and deployment.

No benchmark scores have been measured or are claimed.

## Technology stack

- Python 3.12
- Pydantic
- Google GenAI SDK
- Tavily Python SDK (connectivity smoke test only)
- `python-dotenv`
- pytest

## Folder structure

```text
.
├── README.md
├── .gitignore
└── backend
    ├── core
    │   ├── config.py
    │   ├── llm_client.py
    │   └── console.py
    ├── data
    │   └── seed_questions.json
    ├── engines
    │   ├── attacker.py
    │   └── prompt_validator.py
    ├── generated_prompts       # local outputs; intentionally git-ignored
    ├── schemas
    │   └── prompt.py
    ├── tests
    │   ├── fixtures
    │   │   └── prompt_quality_cases.json
    │   ├── test_attacker.py
    │   ├── test_prompt_validator.py
    │   └── test_module1_regressions.py
    ├── list_models.py
    ├── run_attacker.py
    ├── run_final_validation.py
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
```

`GEMINI_FALLBACK_MODEL` is optional at runtime. Both keys must be available to
use their respective integrations; the attacker requires the Gemini key.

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

Run the bounded three-language Module 1 calibration separately with:

```powershell
.\venv\Scripts\python.exe run_final_validation.py
```

It uses one shared cap of six API attempts, disables retries/fallback and
regeneration for that run, and atomically updates
`generated_prompts\module1_final_validation.json` after each case before
displaying prompt text. A terminal without Hindi-capable Unicode support gets
escaped text; the saved JSON retains UTF-8 characters.

## Tests

Offline tests mock all Gemini calls and do not consume API quota:

```powershell
cd D:\sach-check-ai\backend
.\venv\Scripts\python.exe -m pytest -q `
  tests\test_attacker.py `
  tests\test_prompt_validator.py `
  tests\test_module1_regressions.py
```

The two `test_target*.py` files are paused Module 2 work and are not included
until their production modules are implemented.

## Known limitations

- A small alias list catches known forms, not every translation or paraphrase.
  An alias already present in the seed question is not treated as leakage by
  itself; an explicit answer assertion still triggers the check.
- Semantic model judgments are probabilistic and can miss drift or false
  premises; they are not independent fact verification.
- No target model, evidence verification pipeline, or repair engine is
  implemented yet.
- Seed evidence and semantic validity require human review; a reachable URL or
  supporting passage alone is not treated as verified ground truth.
- Provider model access, service behavior, rate limits, and cost can change.

## Roadmap

1. Human-review and refine the Module 1 seed set and generated prompts.
2. Implement the Target LLM Engine and reproducible evaluation records.
3. Add source-grounded evidence verification with provenance and review status.
4. Implement answer repair and comparative evaluation.
5. Expand the curated multilingual benchmark only after the pipeline is stable.
6. Add a UI, persistence, and deployment after core evaluation behavior is
   validated.
