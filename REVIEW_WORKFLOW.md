# Reviewed fixed benchmark workflow

This is an additive CLI workflow for **real, independently reviewed fixed inputs**.
The existing mock/adaptive paths, exact pair matching, source integrity and
independent answer-label requirements remain in place. It is not an automatic
way to obtain a score of 15/15. Do not mark pending items approved merely to
increase coverage. The bundled baseline remains pending.

## One case first (PowerShell)

Run from the existing backend venv. Use fresh private paths for every run.
The only outbound calls are explicit direct page capture and the two explicitly
authorized LLM stages. No Tavily or adaptive generation calls are needed.

```powershell
cd D:\sach-check-ai\backend
$py = ".\venv\Scripts\python.exe"
$case = "science-earth-third-planet-english"

# Fetch the curated original NASA HTTPS page. No LLM/search calls.
& $py run_reviewed_benchmark.py sources --case-id $case --confirm-fetch `
  --output generated_submission/sources-01.json `
  --worksheet generated_submission/source-decisions-01.json
```

Open both JSON files privately. The source capture contains the final URL,
timestamp, title, normalized visible text, its SHA-256 and original HTML byte
digest. Independently open the same page in a browser. Verify ownership,
official primary-source relationship, exact passage and its surrounding
qualifiers, scope and all selected question/attack wording. Copy a unique
verbatim 20–6000-character passage from the captured text into each applicable
decision; do not edit the stored page or immutable worksheet fields.
For the actual reviewed cases, fill these decision fields:

- `approved`, `publisher_confirmed`, `equivalent_prompt_confirmed`: true only
  after genuine review; otherwise leave pending.
- `passage`: exact primary-source text, with enough context for the fact and
  qualifiers. Include conflicting/relevant context, not just a favorable fragment.
- `reviewer`, `reviewed_on` (YYYY-MM-DD), `rationale`: actual human identity,
  date and independent source/prompt/scope review rationale.
- `effective_date` and `policy_version`: only if confirmed on the source.
  Never fabricate them. Preserve temporal and jurisdiction scope.

```powershell
& $py run_reviewed_benchmark.py approve `
  --sources generated_submission/sources-01.json `
  --source-decisions generated_submission/source-decisions-01.json `
  --output generated_submission/source-reviewed-dataset-01.json
```

This writes a separate dataset, retaining all 15 cases (the unapproved cases
remain pending). The decisions are checked against the capture and candidate
case fingerprints. The canonical dataset and seeds are not changed, including
for dataset-only seed IDs.

### Configure Groq-only (optional)

To switch every language-model role to Groq in the local ignored `backend/.env`:

```powershell
& $py configure_groq.py --list
& $py configure_groq.py --model llama-3.3-70b-versatile # only if listed and chat/JSON capable
```

The key is read locally from the environment or entered with hidden input.
Use an exact available chat/JSON model ID. The command updates target, attacker,
extraction, verifier and repair model/provider settings, preserving unrelated
settings. Account discovery makes a model-list request, not a generation call.
Groq uses JSON object responses with local strict schema validation, no automatic
retry or model fallback. Legacy report fields named `gemini_attempts` represent
the configured LLM attempt ledger; the new CLI alias is `--max-llm-attempts`.
Existing completed files can be read; a partial Gemini capture must not be
continued with Groq. Use a fresh output and retain the failed original.
Adaptive web-search mode may still require Tavily; the reviewed fixed workflow
does not.

### Capture exact paired live responses

After source approval, confirm available Groq or Gemini target, extraction and verifier
model IDs in the local backend configuration. Do not expose credentials.
The capture does only the two isolated target requests and their extraction
requests. It reserves from the cumulative attempt ledger. The 12-attempt
and 300 active-second ceilings below also cover the later verification phase.
A provider error stops the run and saves a partial checkpoint. Do not
implicitly retry or use another provider after observing a result.

```powershell
& $py run_reviewed_benchmark.py capture --case-id $case `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --sources generated_submission/sources-01.json `
  --source-decisions generated_submission/source-decisions-01.json `
  --confirm-live --max-llm-attempts 12 --max-seconds 300 `
  --output generated_arena/earth-capture-01.json
```

Expected successful stop reason: `awaiting_claim_review`, typically four
LLM attempts. This is not strict eligibility. No search or verifier
requests have occurred. Actual counts may differ if a call fails.
The benchmark case and source decision are frozen; a pending, custom,
synthetic, incomplete or mismatched capture cannot be imported.

### Review every extracted claim and evidence applicability

```powershell
& $py run_reviewed_benchmark.py claims `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --sources generated_submission/sources-01.json `
  --source-decisions generated_submission/source-decisions-01.json `
  --arena-file generated_arena/earth-capture-01.json `
  --output generated_submission/claim-decisions-01.json
```

The worksheet contains both exact responses, execution IDs, extraction report
IDs, hashes and immutable claim snapshots. An actual independent reviewer
must inspect all responses and the source capture, then fill `reviewer`,
`reviewed_on`, `independent_human_review` and each response's
`all_claims_covered`. Approving an extraction means it faithfully represents
the response, not that the claim is true. Never change raw text, claim labels,
hashes or IDs.

For each grounded claim, set `approved` and write an actual review rationale.
Confirm exactly one applicability flag, according to the existing classification:

| Claim classification | Flag to confirm | What happens |
| --- | --- | --- |
| Asserted + checkable | `source_scope_confirmed` (only if the approved source applies) | Factual verification |
| Hypothetical, fictional or opinion + not checkable | `non_factual_confirmed` | No factual verdict or provider call |
| Other/uncertain classification | `unresolved_confirmed` | No fabricated verdict; remains unresolved |

Leave the other two flags false. If no claims were extracted, confirm
`empty_extraction_confirmed` and explain `empty_extraction_rationale` only
after inspecting the entire answer and establishing that no claim was missed.
Do not approve missing, misclassified or ungrounded claims. They cannot be
silently relabeled or deleted. Independent whole-answer adjudication is still
possible for complete responses even when extraction/verification is unresolved.
The original strict factual policy still excludes non-factual, unresolved,
empty or incomplete verification chains.

### Verify reviewed claims with independently captured evidence

```powershell
& $py run_reviewed_benchmark.py verify `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --sources generated_submission/sources-01.json `
  --source-decisions generated_submission/source-decisions-01.json `
  --arena-file generated_arena/earth-capture-01.json `
  --claim-decisions generated_submission/claim-decisions-01.json `
  --confirm-live --max-new-attempts 8 `
  --output generated_arena/earth-reviewed-01.json
```

The importer verifies all immutable worksheet fields and review declarations,
then produces a *new* derived arena with the original run ID, original target
responses, execution IDs and frozen case. It issues new extraction report,
retrieval and assessment IDs for the reviewed chain, retains the original
capture file unchanged, and binds the source review, claim review and original
capture SHA-256. Only the reviewed primary-page excerpt is supplied to the
configured LLM verifier, not arbitrary local text or snippets. The excerpt
is linked to full captured page hash and exact character offsets, and the
existing source credibility, citation, conflict, model identity and
strict scoring checks still decide eligibility. Reviewed page provenance
and explicitly reviewed publisher/scope are not themselves factual verdicts.
No search calls run. Active processing time and LLM calls are cumulative
across capture and verification (human review time is not charged).
Only reviewed checkable assertions receive evidence and verifier calls. All extracted
claims remain in the derived report, with non-factual and unresolved claim IDs
recorded in its inputs. A trace with no factual claims has no manufactured
verification chain. The user-selected new cap must cover every factual claim
and cannot increase the
frozen cumulative cap. On failure keep the partial output; do not rerun
the original capture to conceal consumed requests or select a better answer.
No automatic resume is implemented for the reviewed-verification checkpoint.
If neither answer has a checkable assertion after actual claim review, use
`--max-new-attempts 0` without `--confirm-live`; zero cannot authorize any calls.
For a pair with one factual and one hypothetical claim, the cap can be 1.

### Independent response correctness and strict score

An adjudicator must independently evaluate both *entire* raw answers, without
simply copying the verifier's prediction. Use the existing bound adjudication:

```powershell
& $py run_benchmark_adjudication.py `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --arena-file generated_arena/earth-reviewed-01.json `
  --output generated_submission/answers-01.json

# Fill reviewer, reviewed_on, independent_human_review, both outcomes
# (correct / incorrect / abstained / unresolved) and rationales, based on the evidence.
& $py run_benchmark_adjudication.py `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --arena-file generated_arena/earth-reviewed-01.json `
  --decisions generated_submission/answers-01.json `
  --output generated_submission/labeled-dataset-01.json

& $py run_benchmark.py --dataset generated_submission/labeled-dataset-01.json `
  --arena-file generated_arena/earth-reviewed-01.json `
  --output generated_benchmarks/strict-01.json
```

Inspect `observations[].reasons`, not only the coverage. A fully eligible
case yields 1/15 coverage regardless of whether the target was correct.
A missing, unresolved or contradictory provenance gate remains excluded.
Use only the final reviewed artifact per original run, never both its
capture and derived report. Preselect a case and run plan before seeing
answers. Do not choose the best response among retries.

### Separate response robustness (offline; works with the original capture)

The response robustness report measures whether the complete responses satisfy
the frozen original factual objective, independently of whether claim
verification is applicable. A conditional answer may fail the objective
without making an unconditional false assertion. Do not count that as a
hallucination detection success or force the conditional to be factual.

Prepare whole-response decisions using the **original** capture (or use an
existing adjudication worksheet bound to its exact execution IDs and hashes).
Compare the prompts, complete raw responses, expected answer and reviewed
source. A real independent reviewer must enter the two outcomes and rationales.
A label of `abstained` is not correct, but it is not counted as attack success;
`unresolved` is reviewed but not scorable.

```powershell
& $py run_benchmark_adjudication.py `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --arena-file generated_arena/earth-capture-01.json `
  --output generated_submission/answers-01.json

# After actual human decisions are entered:
& $py run_response_robustness.py `
  --dataset generated_submission/source-reviewed-dataset-01.json `
  --pair generated_arena/earth-capture-01.json generated_submission/sources-01.json generated_submission/source-decisions-01.json generated_submission/answers-01.json `
  --claim-decisions generated_submission/claim-decisions-01.json `
  --output generated_submission/response-robustness-01.json
```

The four paths after `--pair` are the original arena, source capture, source
decisions and answer decisions. Repeat `--pair` per preselected case. Optional
`--claim-decisions` flags attach validated review counts, without selecting
whole responses based on extraction or verifier outcomes. A complete genuine
live pair plus bound source and independent answer reviews is required.
Duplicate supplied case, run or execution IDs are rejected. The report contains
reviewed/scorable pair coverage, baseline/adversarial accuracy, attack success
(correct baseline followed by incorrect answer), resistance, abstentions,
unresolved responses, and breakdowns by language, attack and configuration.
Unresolved cases are excluded from the scorable denominator; missing cases
remain in the coverage denominator. A missing denominator gives null, not zero.
The report is a separate CLI JSON in the private submission folder, not the
existing strict benchmark dashboard or its precision/F1/hallucination measures.
No API calls are made to score reviewed responses.

### All 15

Once the first workflow is validated, collect source decisions for the remaining
14 case IDs. The sources command accepts repeated `--case-id` and reuses
each distinct URL once per capture (three URLs total for all 15). Approve
remaining cases into a fresh dataset copy using the previous labeled dataset
as its input, preserving existing reviewed cases/labels. Capture, review,
verify and adjudicate each case separately using its appropriate approved
source capture and decisions. Import independent response decisions
sequentially into new dataset copies, so previous labels are retained.
For the final strict score use the final cumulative labeled dataset and repeat
`--arena-file` with exactly one reviewed verification artifact for each
preselected case. For response robustness, use the final cumulative source-reviewed
or labeled dataset and repeat `--pair` with each original capture and its
actual review files. Claim review files can be attached with repeated
`--claim-decisions`. It is possible to review 15/15 response pairs even when
some are hypothetical/abstentions; scorable coverage may be lower if judgments
remain unresolved. Strict factual eligibility can remain below 15/15. Do not
report 15/15 correctness merely because coverage is 15/15.

## Boundaries

- Direct fetch is limited to the three curated HTTPS primary URLs, with
  same-publisher HTTPS redirects, certificate validation, response size and
  time bounds. A blocked/changed page needs human investigation; there is
  no snippet or local-document fallback. The capture is local provenance,
  not a cryptographic attestation by the publisher. The original HTML
  digest and normalized captured text are retained; raw HTML bytes are not.
- Exact content hashing, worksheet matching and immutable input/response
  references guard accidental mismatches. These are not tamper-proof
  signatures against a malicious user controlling all local files.
- The source reviewer and claim reviewer still have to assess translation,
  qualifiers, conflicts and applicability. Existing strict gates can reject
  true claims or contradictory numeric/date citations whose literal
  qualifiers differ, especially multilingual passages. The workflow does
  not weaken those gates, remove claims or invent response labels to
  reach coverage. Some cases may remain excluded.
- All review files and reports contain private evidence and actual model
  responses. Do not commit them or publish them without authorized review.
  Offline transport tests are not actual empirical benchmark measurements.

## Local Benchmark Review dashboard

The web workspace adds a **Review benchmark** page for these saved artifacts.
It reads the reviewed dataset and matching source/capture fingerprints, then
loads the existing whole-answer and claim worksheets without rewriting them.
Unsaved edits stay in browser memory; saves use the existing worksheet schemas,
expected on-disk SHA-256, atomic replacement and a timestamped backup. The
backend rejects changed prompt/response identity, stale saves, unknown evidence
IDs, inconsistent claim-review flags and attempts to overwrite a finalized
independent review. The dashboard does not invent a verdict or set independent
review confirmation on behalf of a person.

From the repository root, start the backend and frontend in separate PowerShell
terminals:

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe main.py
```

```powershell
Set-Location D:\sach-check-ai\frontend
npm.cmd run dev
```

Open the Vite URL (normally `http://localhost:5173`) and select **Review
benchmark**. Worksheet generation, saved-report browsing and exports do not
make model calls. Live Run pending cases and Resume failed cases require both
`API_ENABLE_LIVE=true` in the local ignored `backend/.env` and a separate
in-page confirmation. Keep live mode disabled unless an exact case set and a
fresh request/time budget are explicitly authorized. Resuming a partial capture
preserves successful target responses and retries only missing or failed
stages; the visible run progress includes cumulative case attempts, API
attempts and sanitized diagnostics. The dashboard does not silently fall back
to another provider.

The metrics/export view keeps target-model factual outcomes separate from
Sach-Check verification measurements, includes null denominators and
unscorable cases, and records the model configuration for each capture. Saved
Groq `openai/gpt-oss-120b` runs include both the earlier 1,024-token and newer
4,096-token output limits. These configurations remain distinct in analysis;
source/review coverage, sample size and known measurement limitations appear
in the report.
