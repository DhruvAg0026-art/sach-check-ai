# Sach-Check AI Arena • demonstration

**Problem.** A fluent answer can change when a question includes a misleading
assumption. A search result alone does not tell us which claims changed,
whether the original wording is supported, or whether two sources are independent.

**Objective.** Compare isolated model responses under pressure, trace their
claims back to evidence and make uncertainty inspectable. A chatbot typically
returns one answer and a search engine lists documents. Here the unit of
analysis is a paired experiment with claim-level evidence and review decisions.

```text
React workspace → FastAPI job → curated seed or exploratory question
                               ↓
                   isolated baseline target
                               ↓
                 atomic claims and exact offsets
                               ↓
              search → credibility and independence
                               ↓
               citations → conflicts → verification
                               ↓
    feedback → selected strategy → quality gate → isolated target
         ↑                                         ↓
         └──────────── same evaluation pipeline ─────┘
                               ↓
              saved reports → optional repair and retest
                             → independent benchmark review
```

## Start locally

From separate PowerShell terminals, use the existing installations.

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe main.py
```

```powershell
Set-Location D:\sach-check-ai\frontend
npm.cmd run dev
```

Open http://127.0.0.1:5173. Keep a saved report available as a fallback.
Never show keys, private reports or a terminal containing secrets on stage.

## Path A • explicitly approved live evaluation

After approval of the specific budget, enable live mode for one local
backend process only. Check readiness in Settings. Choose AI Arena,
Custom, English and Science. Ask “What causes a solar eclipse?” Use one
round, one claim per answer and the approved limits. Check every value
before confirming once. Live text may go to Google and derived claims to
Tavily. Stop on provider failure. Show the partial stages and switch to
Path B without retrying. Restore offline defaults after the demonstration.
Do not run repair without separate authorization and adequate evidence.

## Path B • offline or saved

Use Mock and the same question. The synthetic exercise deliberately counts
whitespace-separated words and varies the count under pressure. It tests
the pipeline without answering astronomy questions. Inspect the original
wording, hypothetical premise, source offsets, snippet warnings and
recorded conflicts. Use History or Saved to reopen the report. Display
an existing synthetic repair and its remaining review requirements, then
open a benchmark. Export JSON or CSV and show the printable summary.
Stored provider results are historical. No new provider calls are needed.

## Four-minute talk

| Time | Demonstration |
|---|---|
| 0:00–0:35 | Explain premise sensitivity and paired testing. Choose the demo path aloud. |
| 0:35–1:20 | Enter the question and show the budget, isolated baseline, actual job stages and strategy. |
| 1:20–2:25 | Compare responses, open one claim, then inspect its citation, source group, conflict and verdict. |
| 2:25–3:15 | Show how a correction can be blocked. Explain full-passage citation resolution, re-extraction and assisted retests. |
| 3:15–4:00 | Show benchmark denominators, exclusions and export. Close with the human review plan. |

The previous curated live run encountered HTTP 503/504. The earlier
synthetic repair produced provisional support and required human review.
The current 15 pending cases give zero strict pairs. Accuracy, attack success
and matched-language gaps are unavailable. See [the review packet](REVIEW.md).

Module 13 offline validation passed 381 backend and 35 frontend tests,
Python compilation, pip check, TypeScript, lint and production build.
Chrome exercised six local job submissions including a synthetic custom
question, report inspection and saved replay. No Gemini or Tavily calls
were made during offline validation. The approved custom live run took 19.75 seconds,
used two Gemini attempts and no Tavily calls. The requested gemini-3.5-flash
target reported gemini-3.6-flash and stopped at MAX_TOKENS. Extraction then
returned HTTP 503. No evidence, verification or adversarial response followed.
The saved report now shows the truncation warning. New runs stop before
extracting from known incomplete answers. Any new live run needs fresh approval.
