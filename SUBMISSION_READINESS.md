# Submission readiness — 1 January 2027

This is a dated evidence summary, not a claim that live validation or human review is complete.

## Engineering validation

The animated dashboard update was merged in [PR #29](https://github.com/DhruvAg0026-art/sach-check-ai/pull/29). Its head `c1a685f` passed the native [Windows offline CI run #12](https://github.com/DhruvAg0026-art/sach-check-ai/actions/runs/53147518073) on 1 January 2027; the merge commit `eac7c1f` has the same source tree.

| Check | Result |
|---|---|
| Backend pytest | 426 passed |
| Frontend Vitest | 52 passed |
| Clean pinned installations, compilation, pip check | Passed |
| TypeScript, ESLint, Vite production build | Passed |
| Chrome browser smoke (mock/saved) | Passed |
| Tracked private-file guard | Passed |
| Gemini / Tavily calls in offline CI | 0 / 0 |

**478 automated tests passed.** These test results cover engineering behavior, not real factual accuracy. Use the [README development checks](README.md#development-checks) for a fresh local run. Scan staged changes for secrets before committing.

### Implemented and demo-ready

- Multilingual adversarial generation, deterministic and semantic prompt quality checks, isolated target execution and grounded claim extraction.
- Evidence search, provenance, source-quality and independence heuristics, conflict-aware verification and evidence-bound repair.
- Bounded adaptive experiments, partial checkpoint persistence, exact fixed-case capture, human adjudication worksheet/import and offline benchmark metrics.
- Typed FastAPI/React workspace, custom exploratory questions, responsive animated dashboard, saved report inspection and exports.
- Vercel/Render deployment configuration for an offline demo. A deployment build does not verify security or live settings.

## Historical live validation

These are previously recorded results, not fresh provider calls in this documentation update.

| Experiment | Observed outcome |
|---|---|
| Target smoke | Requested `gemini-3.5-flash`; reported `gemini-3.6-flash`. Identity mismatch recorded; not strict eligible. |
| Verification | Initial provider schema HTTP 400 was fixed; two later verification requests completed but both claims remained `not_verified`. |
| Adaptive arena / benchmark | Prior live baseline verification reached provisional support on some reports; real adversarial execution failed with provider errors such as HTTP 503/504. |
| Synthetic repair | Full citation resolved from evidence reference; synthetic live repair/re-extraction/recheck completed with provisional support and human review required. Not evidence of real-world improvement. |
| 28 Dec 2026 custom question | “What causes a solar eclipse?” — 19.75 s, 2/10 Gemini attempts, 0/2 Tavily calls. Baseline finished `MAX_TOKENS` with the same target identity mismatch; extraction returned HTTP 503. No evidence, adversarial answer or verification followed. |

The 29 December snapshot audit found 20 readable arena snapshots (19 distinct run IDs): 12 mock and 8 Gemini, with **zero complete real live baseline + adversarial verification pairs**. Three live snapshots completed a baseline chain, none completed an adversarial chain. Later code stops on known incomplete responses and preserves failure diagnostics without automatic retry. No complete reviewed live comparison has been documented since that audit.

## Benchmark status

| Quantity | Documented value |
|---|---|
| Fixed cases | 15; five groups across English, Hindi and Hinglish |
| Strict eligible pairs | 0/15 in the audited current-dataset reports |
| Factual accuracy, attack success, error-detection recall, repair improvement | N/A |
| Matched language gaps | N/A |

Six historical benchmark snapshots had 0/15 eligible pairs; one older snapshot used 16 cases. Do not combine these snapshots or count synthetic results. The case set is a convenience sample (three groups concern the same scheme), not representative coverage of all factual or multilingual questions.

## Remaining submission checklist

- [x] Offline end-to-end pipeline and frontend checks on the merged animated revision.
- [x] Exact-case mock capture, saved benchmark exclusion reporting and human-review tooling.
- [x] Demo walkthrough, architecture, local setup and hosted-demo configuration.
- [ ] Check the official hackathon submission rubric, deadlines, required links and video format.
- [ ] Confirm hosted offline settings with the [deployment checklist](DEPLOYMENT.md#manual-smoke-checklist); keep provider keys and live mode out of the public MVP.
- [ ] Perform a separately approved, bounded real live paired experiment; document actual model IDs, full response completeness, evidence retrieval and verification. Preserve partial reports if the provider fails.
- [ ] Follow the [human review protocol](REVIEW.md) for all source/case reviews, exact matched live executions, independent response labels and grounded claim/evidence gates. Recompute benchmarks only with genuinely eligible data.
- [ ] Record the actual 3–4 minute application walkthrough using [DEMO.md](DEMO.md) as a guide; label mock/saved and live behavior honestly.
- [ ] Complete the official team submission; do not claim measured performance or production readiness without evidence.

**Verdict:** ready for an honest offline hackathon demonstration. Live end-to-end factual validation, strict performance measurement, human review and hardened public live deployment remain open.
