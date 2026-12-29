# Sach-Check AI Arena — submission readiness

Audit date: 29 December 2026. Scope: the user-provided ZIP snapshot and the offline changes in this handoff. No changes have been made to the user's Windows Git checkout or GitHub repository. No Gemini, Tavily or other paid provider requests were made. Official hackathon rubric and final submission form requirements have not been supplied for independent verification.

## What was completed

| Area | Result |
|---|---|
| Existing architecture | Thirteen modules and stabilization code present, preserved |
| Offline regression | 426 backend tests passed again; the snapshot's initial suite was 399 |
| Frontend regression | 40 original test cases passed with an offline JSDOM compatibility runner; TypeScript and ESLint pass |
| CI | Windows pull-request offline validation workflow prepared; remote execution pending |
| Real-adapter regression | Curated and custom live-style execution paths exercised with offline mocked transports; no actual provider calls |
| Benchmark matching | Exact fixed-input comparisons now take precedence over unrelated paraphrases; multiple exact attempts stay ambiguous |
| Reproducible fixed capture | Dedicated runner executes the exact frozen baseline and adversarial inputs for all 15 cases; 15/15 mock pairs tested, including Hindi and Hinglish; no prompt-generation calls |
| Human adjudication | Private worksheet and validated importer bind independent labels to exact response hashes and execution IDs, reject altered content, retain decisions without fabricating reviews |
| Catch-rate display | Existing response-level recall now explicitly named in dashboard, benchmark results and analysis; null denominators remain N/A |
| Saved report inventory | Offline CLI reads report schemas, marks invalid files and duplicate run IDs, records stage completion and prepares review tasks |
| Source review | All 15 exact case prompts prepared; NASA and PMJDY primary-page notes plus UN indexed-source limitation recorded |
| User-facing docs | Recording script and judge Q&A; architecture in existing DEMO.md; six-slide pitch and captioned offline walkthrough prepared separately |
| Failure diagnostics | Unexpected worker errors log only job ID, stage and exception class, never raw exception messages |
| Security | Clean deliverables exclude .env, Git history, dependency directories, report JSON and editor runtime artifacts |

## Verified archived results

The supplied ZIP contained 20 readable Arena report snapshots: 12 mock and 8 Gemini. One run had two snapshots (19 distinct run IDs total). The mock workflow completed both pipelines in 12 snapshots. There were **zero complete non-synthetic live baseline + adversarial verification pairs** and zero exact live response pairs available for independent review in the supplied snapshot.

Three live snapshots had a complete baseline processing chain, but none completed an adversarial chain. The newest live snapshot of this kind stopped with `internal_error` after reserving generation; the baseline had recorded source retrieval and provisional support. Its requested and reported model IDs differ. The actual exception is not captured in that report, so its cause remains unconfirmed. Another live report stopped at MAX_TOKENS followed by extraction HTTP 503 (older behavior). Module 9 live runs reached baseline verification but failed adversarial execution. These are historical reports, not fresh provider validation.

Seven saved benchmark snapshots were found: six reported 0/15 eligible pairs; one reported 0/16 (a different historical case count). The current bundled dataset has 15 pending cases across five groups in English, Hindi and Hinglish. All strict performance metrics with zero denominators remain undefined. No factual correctness, attack success, catch rate, repair improvement or language-gap claims follow from these data.

## Checks and limitations

- Backend: 426 passed in the compatibility environment, with external IPv4/IPv6 connections blocked for the final run. Python package compilation passed.
- Tests used available Linux Pydantic/FastAPI and pure-Python portions of the bundled SDK dependencies. The Windows-only native tiktoken dependency was not exercised; a test-only sentinel prevents accidental tokenization. This is not a clean installation of the pinned Windows requirements. Do not deploy the compatibility setup.
- Frontend: TypeScript and ESLint passed using the bundled pure-JavaScript packages. All 40 original frontend test cases passed using a compatibility harness that executes the source test bodies with JSDOM and Vitest assertion/spy libraries; this is NOT a native Vitest run. The ZIP contains Windows Rollup native packages and no Linux Rollup binary; native Vitest and production build remain unvalidated here. Chromium launch failed because its native executable is absent. Run the Windows checks below before merging.
- Fresh fixed Hindi offline run: exact Hindi baseline and false-premise prompts executed, synthetic English responses preserved, provisional results supported and unverifiable respectively, both final factual verdicts not_verified, stop reason round_limit. Replaying the report in the saved benchmark gave 0/15 strict pairs, zero new calls.
- Added a Windows GitHub Actions pull-request workflow, with live mode disabled and no provider credentials. It includes fresh pinned dependency installation, backend and frontend tests, compilation, lint, build and Chrome smoke. This workflow has not run on GitHub.
- Six-slide pitch deck and captioned mock walkthrough are separate deliverables. The walkthrough uses actual saved mock report values and rendered slides, not a screen recording or actual live model demonstration. No voiceover or soundtrack was added.
- No Gitleaks executable was available in this environment. The deliverables were screened for common credential-shaped patterns and restricted paths, but that is not an exhaustive secret scan. Run the user's installed Gitleaks locally. The original upload contains a real .env file; it was not read or used. Rotate affected API keys if there is any doubt about who can access the original archive, and never redistribute that archive.
- Source research did not grant human approval. Reviewers must verify primary pages and scope, preserve full passages, and independently label the actual complete responses. The UN page's official indexed content was available, but its direct page could not be opened in the review session.
- This codebase currently has Gemini target/attacker/extractor/verifier adapters and separate configurations, not independent third-party models. Correlated same-family judgments limit conclusions. Full-page evidence acquisition remains manual or provider-supplied; snippets are not authenticated page content.
- 15 cases are a small convenience sample (three groups concern PMJDY). A larger/domain-balanced test set is recommended after the current cases are reviewed. The application is a local demonstration, not a hardened public service.

## Remaining gates — do not mark complete prematurely

1. **Local retest**: run full backend and frontend tests, production build and local browser smoke on Windows using the existing venv and npm dependencies. Confirm no secret-pattern matches in staged files.
2. **Live demo**: explicitly authorize one bounded exploratory experiment (prefer one short factual question, one round, one claim per response). Use verified available target/attacker/extractor/verifier IDs, record actual reported identities, stop on provider failure, and preserve output. If the provider returns a different identity, leave strict eligibility false. Capture the sanitized job ID/stage/exception-class log if an internal error returns.
3. **Human source review**: verify each reference and all three language versions; complete real decisions and timestamps. Check original-page evidence and exact source offsets. Never approve a source or case just because the application suggested it.
4. **Strict benchmark**: preselect fixed exact case inputs, collect genuinely matched isolated executions, review actual answers independently by execution ID and SHA-256 and re-run the saved benchmark with the reviewed artifacts. Current adaptive prompt generation is exploratory; it does not guarantee exact predetermined adversarial wording. Use the new `run_fixed_benchmark.py` runner for preselected exact pairs and `run_benchmark_adjudication.py` to prepare and validate the independent review worksheet. The code is complete and tested offline; actual reviewed live pairs, authenticated source passages, reviewed extraction and verification artifacts are still needed. At least five matched groups are required by the current language-gap policy. Do not turn off strict gates to obtain numbers.
5. **Hackathon submission**: confirm official rules and video length, record a real 3–4 minute mock or authorized live walkthrough from the local app, use the prepared slide deck and captioned offline walkthrough as draft materials, and disclose live/provider and benchmark limitations. Actual app screen recording, official rubric check and submission remain pending.

## Local Windows commands

Use a new feature branch based on the same stabilization snapshot. If any local changes exist, review them before applying the small update archive. Preserve `.env`, `venv`, `node_modules`, generated reports and Git history. The full clean archive is for inspection or fresh installation; the small update archive contains only changed/new files.

```powershell
Set-Location D:\sach-check-ai
git status --short
git branch --show-current
```

After applying the changes:

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m compileall -q .
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe run_submission_audit.py `
  --arena-dir generated_arena `
  --output generated_submission/review-01.json

Set-Location D:\sach-check-ai\frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run smoke
```

For the exact-case offline demonstration:

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe run_fixed_benchmark.py --list
.\venv\Scripts\python.exe run_fixed_benchmark.py `
  --case-id science-earth-third-planet-hindi `
  --provider mock `
  --output generated_arena/fixed-hindi-mock-01.json
```

Run the existing saved benchmark against that report: the mock pair must remain excluded. Use fresh output names. See README.md for the reviewed-live capture and worksheet/import commands.

Use DEMO.md and DEMO_SCRIPT.md for the two local servers and walkthrough. If `review-01.json` exists, use a fresh name.

**Final verdict:** offline engineering and submission preparation are ready for review. The supplied offline CI workflow must pass remotely; live verification, independent benchmark measurements, actual UI recording and public deployment are not signed off. GitHub was not connected in this session; no remote changes were made.

## Git handoff (after Windows validation)

Only stage the files listed in the cumulative update. Read the staged diff and stop if any check fails. Do not stage real `.env`, generated reports, dependencies or private review decisions.

```powershell
Set-Location D:\sach-check-ai
git add -- `
  .github/workflows/offline-validation.yml `
  .gitignore `
  AGENTS.md `
  DEMO_SCRIPT.md `
  README.md `
  REVIEW.md `
  REVIEW_ALL_CASES.md `
  SUBMISSION_READINESS.md `
  backend/api/jobs.py `
  backend/engines/arena_orchestrator.py `
  backend/engines/benchmark_engine.py `
  backend/engines/fixed_benchmark.py `
  backend/engines/target.py `
  backend/run_benchmark_adjudication.py `
  backend/run_fixed_benchmark.py `
  backend/run_submission_audit.py `
  backend/schemas/adaptive.py `
  backend/schemas/fixed_benchmark.py `
  backend/tests/test_adaptive_arena.py `
  backend/tests/test_api.py `
  backend/tests/test_benchmark_adjudication.py `
  backend/tests/test_fixed_benchmark.py `
  backend/tests/test_submission_audit.py `
  frontend/src/Analysis.tsx `
  frontend/src/Dashboard.tsx `
  frontend/src/Results.tsx `
  frontend/src/contracts.d.ts `
  frontend/tests/analysis.test.tsx
git --no-pager diff --cached --name-only
git --no-pager diff --cached --check
if ($LASTEXITCODE) { throw "Diff check failed" }
git --no-pager diff --cached
$forbidden = git diff --cached --name-only | Where-Object {
  ($_ -match '(^|/)\.env($|\.)' -and $_ -notmatch '(^|/)\.env\.example$') -or
  ($_ -match '(^|/)(generated_[^/]+|venv|node_modules|dist|__pycache__)/')
}
if ($forbidden) { throw "Forbidden staged paths" }
gitleaks git --staged --redact
if ($LASTEXITCODE) { throw "Secret scan failed" }
# Only after local tests and review pass:
git commit -m "feat: complete reproducible benchmark capture and submission preparation"
if ($LASTEXITCODE) { throw "Commit failed" }
git push -u origin HEAD
```

Keep live/strict benchmarking pending unless separately validated and reviewed. Do not merge solely to make the submission look complete.
