# Hackathon demo — Sach-Check AI Arena

## Before presenting

Start the backend and frontend in separate terminals using the [README quick start](README.md#quick-start-windows-powershell). Open http://127.0.0.1:5173, confirm backend readiness in Settings, and keep a saved mock report available. Use an offline demo by default. Never screen-share API keys or private reports.

## Four-minute walkthrough

| Time | What to show | What to say |
|---|---|---|
| 0:00–0:30 | Overview and animated workflow | A fluent AI answer can change under a false premise. Unlike a search engine, our unit of analysis is a paired experiment. |
| 0:30–1:15 | AI Arena: choose the Earth seed and Hindi or Hinglish; select **Mock** and run one round | We isolate the baseline and challenge, keep the target settings consistent, and preserve prompt and language provenance. A curated baseline and a different attack language are cross-language, not a controlled same-language pair. This run is synthetic and demonstrates the workflow, not astronomy accuracy. |
| 1:15–2:10 | Open the completed report; compare answers, filter claims, inspect Source details and Conflict inspector | The system extracts factual assertions, tracks exact response spans, retrieves evidence and assesses sources and independence. A provisional finding is not a verified fact. |
| 2:10–2:50 | Open Answer repair for a selected trace; show a repair, diff or blocked plan | Repairs are evidence-bound. We preserve qualifiers and the original answer, recheck proposed changes, and abstain when evidence is insufficient. |
| 2:50–3:35 | Benchmark: evaluate the saved artifact; show eligibility, exclusions and language groups | The bundled dataset has 15 fixed cases. Mock and unreviewed results are excluded: 0/15 strict eligible pairs in the audited reports; accuracy and attack success are N/A. We never invent scores. |
| 3:35–4:00 | History, export and Settings | Every result is inspectable and exportable. The next milestone is independent source review and complete live paired evaluation. |

Optionally demonstrate the Overview custom-question launcher with “What causes a solar eclipse?” It opens a draft in Arena and requires a separate explicit submit. In Mock mode the custom response uses synthetic word-count fixtures; do not describe it as a real astronomy answer.

## Optional live demonstration

Live is **not required** to demonstrate the engineering workflow. Approve the exact question, model IDs and limits first, configure providers locally and enable live for one backend process. Use one round, one claim per response, capped requests and a 120-second ceiling. Never enter sensitive text.

If a model is unavailable, a response is truncated or a request fails, show the saved partial report and return to Mock or Saved without retrying. Separate authorization is required for live repair. Restore offline settings when done. See [documented validation results](SUBMISSION_READINESS.md#historical-live-validation).

## Likely judge questions

| Question | Answer |
|---|---|
| Why not just Google? | Search returns documents. We compare model responses to controlled challenges and map claims to evidence, provenance, conflicts and review decisions. |
| Which AI is being tested? | The independently configured Gemini target adapter (or deterministic mock). Attacker, extractor, verifier and repair have separate roles; current live adapters share the Gemini family. |
| How do you verify sources? | Tavily retrieves candidates; local rules assess metadata, provenance, credibility and independence. The verifier checks evidence relationships and exact citations. Original-page authentication and human review still matter. |
| What makes this multilingual? | Exact English, Hindi and Hinglish prompts, separate language metadata, Unicode-safe reports and matched-group analysis when eligible. |
| How accurate is the system? | Strict factual metrics are not yet defined. The merged UI revision passed 478 automated offline tests, including a full browser smoke; that is software validation, not a factual accuracy score. |
| What if an API fails? | We stop safely, preserve completed stages and attempts, and show the partial report rather than invent a result. |

For installation and hosting use [README.md](README.md) and [DEPLOYMENT.md](DEPLOYMENT.md). For benchmark review use [REVIEW.md](REVIEW.md).
