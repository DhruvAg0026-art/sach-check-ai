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
`reviewed_on`, `independent_human_review`, each response's
`all_claims_covered`, and each claim's `approved`,
`source_scope_confirmed`, and `rationale`. Approval of extraction means
the claim accurately represents what the model asserted, not that the
claim is true. The page must be applicable to evaluating the claim;
do not approve irrelevant evidence. If claims are missing, misclassified,
unsupported, or ungrounded, stop; never delete or edit a claim to qualify.
A non-asserted/non-checkable claim remains excluded by the current strict policy.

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
The user-selected new cap must cover every claim and cannot increase the
frozen cumulative cap. On failure keep the partial output; do not rerun
the original capture to conceal consumed requests or select a better answer.
No automatic resume is implemented for the reviewed-verification checkpoint.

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

### All 15

Once the first workflow is validated, collect source decisions for the remaining
14 case IDs. The sources command accepts repeated `--case-id` and reuses
each distinct URL once per capture (three URLs total for all 15). Approve
remaining cases into a fresh dataset copy using the previous labeled dataset
as its input, preserving existing reviewed cases/labels. Capture, review,
verify and adjudicate each case separately using its appropriate approved
source capture and decisions. Import independent response decisions
sequentially into new dataset copies, so previous labels are retained.
For the final score use the final cumulative labeled dataset and repeat
`--arena-file` with exactly one reviewed artifact for each preselected case.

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
