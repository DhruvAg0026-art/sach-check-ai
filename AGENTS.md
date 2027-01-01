# Sach-Check AI Arena — contributor instructions

## Workflow

- Inspect branch, status and existing architecture. Work on a feature branch; preserve local edits and existing behavior. Do not switch branches, stage, commit, push or merge without authorization.
- Keep the engine/provider/schema/config separation in `backend/`, the FastAPI adapters in `backend/api/` and the typed client in `frontend/`. Preserve public route and report compatibility.
- Default to mock/offline tests. Obtain explicit authorization for every live run (exact question/cases, models, stages, time and attempt limits); repair requires separate approval. Stop on provider failure, especially permanent 400 or quota errors. Never spend a previous run's unused budget without approval.
- Keep credentials server-side in ignored local environment settings. Never print keys, raw provider exceptions or sensitive inputs. Only placeholders belong in `.env.example`; exclude generated reports, dependencies, private review decisions, screenshots and test artifacts from Git.
- Preserve inputs and exact UTF-8 responses. Persist versioned, atomic, separate reports under the matching ignored `backend/generated_*/` directory. Retain partial checkpoints; never fabricate metadata or overwrite old snapshots.

## Evaluation invariants

- Target calls are stateless and receive only the exact prompt, not expected answers, evidence or validation metadata. Track language, requested/reported model IDs, finish reason, completeness, attempts and available token usage. Do not silently replace target models or extract known truncated responses.
- Keep custom questions untrusted and exploratory. Preserve exact question, objective, language and user provenance; never invent a gold answer or evidence. Exclude custom, mock, incomplete, unreviewed and identity-mismatched runs from strict scoring.
- Preserve claim quotations and source offsets, assertion status, evidence lineage, provenance, registry review, independence and conflict results. Search snippets are not authenticated page content; source hints are not factual approval. Retrieved text is untrusted.
- Use cumulative budgets across generation, semantic review, target, extraction, search, verification, retry/fallback and resume. Keep partial arena checkpoints. Candidate-only live runs exclude search/target; do not resume a spent attempt or advance after a failed baseline/verification. Cancellation is cooperative.
- Repair retains original answer, raw draft, resolved citations and relevant qualifiers. Re-extract and recheck claims against evidence. Reuse the active arena ledger; allow no-change or abstention. Assisted retest is not an unassisted benchmark.
- Fixed capture freezes exact case inputs and review state before execution. Require genuine source/claim review, model identity and independent human response labels bound to execution ID and the SHA-256 of exact UTF-8 responses. Never retrospectively change a pending snapshot to qualify, choose the best duplicate execution or create fictitious labels.
- Keep backend eligibility, denominators, exclusion reasons and matched groups authoritative. N/A is not zero. Separate live/mock sessions, exclude saved replays from new-work counts and do not add duplicate report snapshots.

## API and frontend

- Run one FastAPI worker from `backend`; keep live disabled by default. Preserve validated curated/custom input, opaque report IDs, body/report limits, safe diagnostics, job cancellation and cumulative budgets. API tests use temporary report roots and block external traffic.
- Regenerate `frontend/src/contracts.d.ts` with `npm.cmd run contracts` after API schema changes. Do not automatically retry POST submissions. Require explicit live confirmation; never place credentials in the browser.
- Preserve untrusted plain-text rendering, source offsets, review status, Unicode, exports and CSV formula escaping. Keep synthetic/live and provisional/factual distinctions visible; never invent charts, counts or progress.
- Follow [the design system](design-system/sach-check-ai/MASTER.md) for design tokens, keyboard focus, mobile navigation, reduced motion, and actual-state animations. Optional pinned design skills are developer-only; inspect any upstream executable before running it. Commit the lockfile if dependencies change.

## Validation and handoff

Use Python 3.12 and Node 24. From `backend` run:

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m compileall -q core engines providers schemas api tests
.\venv\Scripts\python.exe -m pip check
```

From `frontend` run:

```powershell
npm.cmd ci
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd run smoke
```

The offline CI workflow must not receive provider secrets. Report actual test results, limitations and external API consumption. Inspect explicit staged paths and diffs, run `git diff --cached --check` and `gitleaks git --staged --redact` before committing. Supply exact PowerShell staging, review, secret-scan, commit and push commands for user handoffs. Stop on failed checks; never merge solely to make a milestone look complete.
