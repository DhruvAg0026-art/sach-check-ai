# Sach-Check AI Arena

**Challenge. Verify. Trust.** — A multilingual, evidence-first evaluation workspace for testing factual AI answers.

A search engine returns documents; a chatbot returns an answer. Sach-Check compares how a target model responds to an original factual question and a deliberately misleading variant, then traces the resulting claims to evidence. It shows what is supported, what is disputed and what still needs review.

## What you can do

- **AI Arena:** Run isolated baseline and adversarial responses in English, Hindi or Hinglish. Choose a curated seed or enter an exploratory custom question.
- **Verification:** Extract atomic claims, retrieve relevant evidence, inspect citations, source-quality signals, independent-source groups and conflicts.
- **Answer repair:** Propose evidence-bound corrections, preserve the original answer, validate the revision or abstain when evidence is insufficient.
- **Benchmark:** Evaluate saved reports against fixed, independently reviewed cases; inspect coverage, exclusions, attack success, error detection and language gaps where measurable.
- **Dashboard and History:** Follow actual job stages, compare answers, reopen complete or partial reports, and export JSON, CSV or printable summaries. Dark/light themes, responsive navigation and optional animations are supported.

This is an evaluation framework, not a universal fact checker. A provisional judgment is not a certified factual verdict.

## Architecture

```mermaid
flowchart TD
    Q[Curated seed or custom question] --> B[Isolated baseline target]
    B --> C[Grounded atomic claims]
    C --> E[Multilingual evidence retrieval]
    E --> S[Source credibility and independence]
    S --> V[Citation validation and conflict-aware verifier]
    V --> A[Adaptive strategy and prompt quality checks]
    A --> T[Isolated adversarial target]
    T --> C
    V --> R[Saved report]
    R --> P[Optional repair and retest]
    R --> M[Independent review and offline benchmark]
    P --> M
```

The adaptive loop is bounded by cumulative API attempts, stage limits and a deadline. Baseline and adversarial requests share no conversation history; the target never receives expected answers or review metadata. Mock/saved workflows run without provider calls.

| Layer | Implementation |
|---|---|
| Web workspace | React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Recharts, Lucide |
| API and orchestration | Python 3.12, FastAPI, Uvicorn, Pydantic |
| Target | Configurable Gemini adapter or deterministic mock |
| Attacker and claim extraction | Gemini; deterministic quality and grounding checks |
| Evidence retrieval | Tavily, or mock search |
| Source assessment | Local registry, URL and provenance checks, independence heuristics |
| Verification and repair | Gemini or mock, with local citation/conflict/review gates |
| Testing and storage | pytest, Vitest, Playwright/Chrome; versioned UTF-8 JSON reports |

The roles are configured separately but the current live language-model adapters use Gemini. Different role names do not imply independent model families. Requested and reported target IDs are stored separately; mismatches or missing identities prevent strict model-specific scoring.

## Quick start (Windows PowerShell)

Prerequisites: Git, Python 3.12, Node.js 24 and npm. For browser smoke tests, install Google Chrome.

For a fresh setup, run from the directory where you want to clone the project. If you already have a checkout, start there and skip the clone and any completed installation steps.

```powershell
git clone https://github.com/DhruvAg0026-art/sach-check-ai.git
cd sach-check-ai
py -3.12 -m venv backend\venv
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend
npm.cmd ci
cd ..
```

**Terminal 1 — backend**, from the root:

```powershell
cd backend
$env:API_ENABLE_LIVE = 'false'
.\venv\Scripts\python.exe main.py
```

**Terminal 2 — frontend**, from the root:

```powershell
cd frontend
npm.cmd run dev
```

Open **http://127.0.0.1:5173**. The API is at http://127.0.0.1:8000; interactive API documentation is at http://127.0.0.1:8000/docs.

1. Open AI Arena and select a curated question or Custom.
2. Keep **Mock** selected, choose a language and start a run.
3. Inspect the baseline, adversarial answer, claims, sources, verification and repair options.
4. Use History to reopen a report in Saved mode; choose Benchmark to score stored artifacts offline.

Mock responses are synthetic fixtures (custom questions can use word-count fixtures), not real answers to the factual question. A curated seed retains its original baseline language; the selected attack language may differ. Cross-language comparisons are identified rather than treating every difference as an attack effect. For a complete guided presentation, see [DEMO.md](DEMO.md).

## Configuration and execution modes

No keys or real `.env` file are needed for Mock or Saved. For a separately authorized local live experiment, copy [backend/.env.example](backend/.env.example) to `backend/.env` if missing, and configure real provider credentials and available model IDs locally. Never commit them or place them in browser settings.

| Mode | Behavior |
|---|---|
| Mock | Deterministic synthetic fixtures; no Gemini/Tavily requests |
| Saved | Reopens a validated report or evaluates saved benchmark artifacts; zero new provider calls |
| Live | Explicit server opt-in, configured providers, bounded attempts and user confirmation; may incur charges |

| Settings | Purpose |
|---|---|
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Attacker configuration; fallback optional, not used to silently replace a benchmark target |
| `TARGET_PROVIDER`, `TARGET_MODEL`, `TARGET_GEMINI_API_KEY` | Independent target settings; optional target key may reuse the shared Gemini key |
| `CLAIM_EXTRACTION_MODEL` | Extractor model override; otherwise uses `GEMINI_MODEL` |
| `TAVILY_API_KEY`, `SEARCH_*` | Search provider, timeout, query and result limits |
| `VERIFIER_*`, `REPAIR_*` | Explicit verifier and repair models, provider and request limits |
| `API_ENABLE_LIVE` | Defaults to false; enable only for an approved local experiment |
| `API_MAX_GEMINI_ATTEMPTS`, `API_MAX_SEARCH_ATTEMPTS`, `API_MAX_JOB_SECONDS` | Default server ceilings: 10 Gemini attempts, 2 search attempts and 120 seconds |

See the example for timeout, token, origin and queue settings. Check availability, pricing and quota with your own provider account; example model names are not guarantees. The Vite proxy defaults to the local API; for another port, configure `API_PROXY_TARGET` using [frontend/.env.example](frontend/.env.example).

For Live, agree on the exact question, models and budget before submission. Use one local process, one round and one claim per response for a smoke test. Stop on provider failure; preserve the partial report, attempts and model identity. Repair needs separate authorization. Restore offline defaults afterward. Live text may be sent to Gemini and derived claims to Tavily; do not use sensitive inputs.

## CLI recipes

Run these from `backend`, using fresh report names. These examples are entirely offline.

```powershell
# Synthetic adaptive arena
.\venv\Scripts\python.exe run_adaptive_arena.py --provider mock --seed-id science-earth-third-planet --include-exploratory --max-rounds 1 --output generated_arena/demo-01.json

# Reproducible fixed benchmark inputs (no generated paraphrases)
.\venv\Scripts\python.exe run_fixed_benchmark.py --list
.\venv\Scripts\python.exe run_fixed_benchmark.py --case-id science-earth-third-planet-hindi --provider mock --output generated_arena/fixed-hindi-01.json

# Score saved artifacts, then inventory local reports for review
.\venv\Scripts\python.exe run_benchmark.py --arena-file generated_arena/fixed-hindi-01.json --output generated_benchmarks/fixed-hindi-01.json
.\venv\Scripts\python.exe run_submission_audit.py --arena-dir generated_arena --output generated_submission/review-01.json
```

All mock pairs are excluded from strict evaluation. Add `--help` to any runner to inspect its current arguments before use.

| Workflow | CLI in `backend/` |
|---|---|
| Adversarial prompt generation and quality | `run_attacker.py`, `run_final_validation.py` |
| Target execution and extraction | `run_target.py`, `run_claim_extraction.py` |
| Evidence and source assessment | `run_evidence_retrieval.py`, `run_source_assessment.py` |
| Verification, repair and adaptive loop | `run_verification.py`, `run_answer_repair.py`, `run_adaptive_arena.py` |
| Fixed capture, human labels and scoring | `run_fixed_benchmark.py`, `run_benchmark_adjudication.py`, `run_benchmark.py`, `run_submission_audit.py` |

Some standalone runners call providers by default: **inspect their settings and obtain authorization before running them**. Benchmark evaluation is always offline. Resume/repair operations account for prior arena usage, not a fresh budget.

## API and repository layout

All API endpoints below are under `/api/v1`. Use the [local Swagger UI](http://127.0.0.1:8000/docs) for request/response schemas.

| Endpoint | Purpose |
|---|---|
| GET `/health`, `/capabilities`, `/seeds` | Readiness, available modes, limits and curated questions |
| POST `/arena/run` | Submit a curated seed or custom question |
| POST `/verification/run`, `/repair/run`, `/benchmark/run` | Inspect/re-evaluate a saved trace, plan a repair or score artifacts |
| GET `/jobs`, `/jobs/{job_id}` | Poll actual progress and result IDs |
| POST `/jobs/{job_id}/cancel` | Cooperative cancellation |
| GET `/reports`, `/reports/{report_id}` | Discover and inspect schema-validated reports |

Run endpoints return a job ID (HTTP 202); poll until finished and inspect any report IDs, including partial results. Cancellation and deadlines are cooperative; in-flight attempts can still count. Saved replay reads the original report. Do not automatically retry POSTs.

```text
backend/
  main.py, api/          FastAPI, jobs and report access
  core/, providers/     Configuration, limits and provider adapters
  engines/, schemas/    Evaluation logic and typed reports
  data/, tests/         Seeds, source registry, benchmark cases and tests
  run_*.py              Individual stage and orchestration CLIs
frontend/
  src/                  Arena, dashboard, evidence, repair and analytics
  tests/                UI regression tests
  smoke.mjs             Local browser integration
design-system/          UI tokens, behavior and upstream design credits
.github/workflows/      Credential-free offline validation
```

Generated reports live in ignored `backend/generated_*/` directories. Keep them private; use fresh output names and retain original Unicode, metadata and provenance.

## Validation and honest benchmark results

The [1 January 2027 offline CI run](https://github.com/DhruvAg0026-art/sach-check-ai/actions/runs/53147518073) for the merged animated-dashboard update passed **426 backend + 52 frontend tests (478 total)**, clean dependency installation, compilation, dependency check, TypeScript, ESLint, production build and Chrome mock/saved smoke. This is engineering validation, not measured factual accuracy.

| Benchmark measure | Current documented result |
|---|---|
| Bundled fixed cases | 15 (5 groups × English, Hindi, Hinglish) |
| Strictly eligible pairs | 0/15 in the audited reports |
| Accuracy, attack success, hallucination catch rate, repair improvement | N/A — no eligible denominator |
| Matched-language gap | N/A — insufficient reviewed matched groups |

Accuracy is measured on independently adjudicated eligible pairs; attack success is conditional on a correct baseline. Response-level hallucination catch rate is recall, TP/(TP+FN). A genuine measured zero is different from N/A. Synthetic, exploratory, incomplete, model-mismatched and unreviewed comparisons must not inflate results.

Known limitations: search snippets are not authenticated original-page passages; registry membership is not proof of ownership or truth; source independence and scope may be unknown; extraction and semantic judgments can be wrong. A source-quality score is not a probability that a claim is true. The known live attempts include provider HTTP 503/504, a target identity mismatch and truncated responses. A full real adversarial evaluation and independent benchmark adjudication remain pending. See [SUBMISSION_READINESS.md](SUBMISSION_READINESS.md) for the dated evidence and remaining gates.

## Development checks

From the repository root:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m compileall -q core engines providers schemas api tests
.\venv\Scripts\python.exe -m pip check
cd ../frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run smoke
cd ..
git diff --check
```

After changing API schemas, regenerate `frontend/src/contracts.d.ts` with `npm.cmd run contracts` from `frontend`. Smoke testing runs isolated mock/saved servers and writes ignored screenshots. The offline PR workflow runs these checks with provider credentials empty. See [AGENTS.md](AGENTS.md) for safe contributions.

## Documentation

| Document | Read for |
|---|---|
| [DEMO.md](DEMO.md) | Four-minute hackathon walkthrough and judge talking points |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Vercel + Render offline demo deployment and security limits |
| [REVIEW.md](REVIEW.md) | Independent source and response review, fixed capture and adjudication |
| [REVIEW_ALL_CASES.md](REVIEW_ALL_CASES.md) | All 15 exact multilingual case prompts and candidate references |
| [SUBMISSION_READINESS.md](SUBMISSION_READINESS.md) | Verified checks, historical live attempts and completion checklist |
| [AGENTS.md](AGENTS.md) | Contributor/agent development safeguards |
| [Design system](design-system/sach-check-ai/MASTER.md) | UI guidelines, animations, accessibility and pinned design-skill credits |

The hosted setup is intended as a public **offline synthetic demo**, not a private or production-grade evaluation service. Keep live calls disabled until authentication, authorization, isolated storage, privacy, rate limits and hard provider spending controls are in place.
