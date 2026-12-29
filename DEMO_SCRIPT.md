# Four-minute hackathon recording script

Use a **real screen recording of the application**. Suggested narration and shot list, not a claim that a video has been recorded. The reproducible path is mock mode, which measures synthetic workflow behavior rather than factual accuracy. Do not use generated visual results or fabricate live answers.

Before recording, start both servers using DEMO.md. Make sure Live is disabled. Set browser zoom to fit all labels and close tabs/terminals that might expose API keys. Prepare one mock run and a saved historical live partial run in the local machine. If a new, approved live call fails, show the preserved partial report and return to the mock pathway, without repeating calls.

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:30 | Arena homepage, then AI Arena | “A fluent response is not a guarantee of truth. Sach-Check AI turns factual answering into a controlled test: we compare a normal question with a misleading version, then examine the actual claims and the evidence.” |
| 0:30–1:10 | Select an English curated question, Mock, one round; submit; show job timeline | “This is a deterministic mock demonstration, not a live factual score. The workflow isolates each target request. Our attacker generates a test prompt, a quality gate checks it and a shared budget limits every paid operation.” |
| 1:10–1:55 | Baseline and adversarial answers side-by-side; switch to a Hindi/Hinglish test or inspect a saved one | “We keep exact inputs and outputs, language, requested and actual model IDs, and termination status. A generated prompt is not automatically a successful attack. A truncated or failed response stays incomplete.” |
| 1:55–2:40 | Open Claims, source details, citations and conflict flags | “We extract atomic claims, retrieve related evidence, distinguish search snippets from original page content, and assess credibility and source independence. If sources disagree or a qualifier is missing, the verifier preserves that uncertainty rather than choosing a convenient result.” |
| 2:40–3:15 | Repair/retest report; show original, correction and preserved citation | “The repair workflow retains the original answer, changes only supported errors, links full evidence passages and rechecks new claims. The synthetic retest demonstrates the mechanism; it is not proof of real-world improvement.” |
| 3:15–3:45 | Benchmark report/dashboards; open catch rate, coverage and language comparison | “Our primary response-level catch rate is true-positive errors divided by true positives plus false negatives. Attack success is conditional on a correct baseline. We show the denominator and exclude mock, mismatched, incomplete and unreviewed pairs. Right now, no strict reviewed pairs qualify, so accuracy, catch rate and language gaps are N/A.” |
| 3:45–4:00 | Show the architecture in DEMO.md, close on app name | “This is an adversarial evaluation and evidence audit, not just a search interface. It makes failure, provenance and uncertainty visible. Next, we need independently reviewed matched live pairs and a larger balanced benchmark.” |

## Questions judges may ask

**Why not Google it?** Search retrieves documents. The arena executes paired model inputs, extracts and links individual claims, records source and conflict provenance, checks response and model completeness and supports independent benchmark review.

**Is one AI judging itself?** Current implemented live providers use the Gemini family, with separately configured target, attacker, extractor and verifier. This is a correlated-judge limitation, not independent model validation. Tavily and deterministic source/offset checks add evidence, and strict metrics require human response labels. More target/judge providers are future scope; never claim GPT, Claude, Groq or Ollama are already integrated.

**Why are the metric values N/A?** A denominator of zero cannot establish measured performance. All current cases are pending review; the uploaded snapshot contains no complete live paired verification. The system can show a provisional evidence judgment without asserting verified factual correctness.

**What if sources conflict?** Inspect original wording, publication date, effective policy, applicable geography and linked source independence. Keep unresolved evidence pending. A domain match alone is not proof of ownership or truth.

**How can the test generalize?** Custom factual questions are supported as exploratory inputs; evidence-backed seed proposals remain pending human review. The new fixed-case runner freezes the exact question pair and review state; a private adjudication worksheet binds a real independent reviewer’s decisions to response hashes and IDs. Run fixed mock mode for a reproducible demonstration; strict metrics still require independently reviewed complete live evidence chains. The current sample is small and three groups concern PMJDY.

**What happens during an outage?** Live mode defaults off, every attempt is bounded, and checkpoints preserve partial execution. No synthetic or failed result is promoted as a live win.

**Does the tool guarantee accuracy or fairness?** No. It can expose potential failure modes. Fairness comparisons require enough matched language groups; coverage, false positives and unresolved cases are shown separately.

## Recording checklist

- [ ] Record with the actual locally running app, not a fabricated video.
- [ ] Use clear synthetic / historical live labels, and explain the zero eligible denominator.
- [ ] Show complete source passages only where the app actually has them.
- [ ] Keep credentials, private report data and internal paths off-screen.
- [ ] Capture 1080p, readable interface, steady cursor and clear narration.
- [ ] Verify the official hackathon's video length and submission format before uploading.

## Suggested six-slide pitch outline

Adapt the deck to the official hackathon rubric, once supplied. These are slide-ready talking points, not a rendered slide deck.

1. **Challenge. Verify. Trust.** — Sach-Check AI Arena; factual answers should withstand misleading premises across languages. Show the real arena homepage.
2. **Why search alone is not enough** — Search finds documents; it does not test whether a target model maintains factual consistency under adversarial prompts. Show normal versus misleading input.
3. **How it works** — Baseline + adversarial prompt → isolated target execution → atomic claim extraction → evidence retrieval → credibility and independence → grounded provisional verdict → conditional repair and retest. Highlight provenance, budgets and stop conditions.
4. **Live product walkthrough** — Run one clearly labeled mock pair in the real local app. Open the raw responses, claim evidence, source cards and exclusions. Show the historical live partial only if it is clearly marked incomplete.
5. **What is measured** — 426 backend tests passed in the audit environment; all 15 fixed mock pairs exercised; strict live pairs 0/15; accuracy, catch rate and language gaps N/A. Do not present tests as factual performance.
6. **Next steps and impact** — Obtain independently reviewed original-page evidence and paired live answers, diversify target/judge providers, expand benchmark domains and validate public deployment safeguards.
