# Human review and strict benchmark protocol

**Status: pending.** The bundled dataset has 15 fixed cases in five groups (English, Hindi and Hinglish). Candidate references and expected answers are not certified ground truth. See [all exact case prompts and source notes](REVIEW_ALL_CASES.md) and the machine-readable [benchmark dataset](backend/data/benchmark_cases.json).

## 1. Review the source and wording

Start with `science-earth-third-planet` and its three language cases.

- Open the actual primary reference. Record the final URL, publisher, access date, page/version if available, exact passage with surrounding qualifiers and source location/offsets in a private record. Keep the case pending if the original page is unavailable or scope is uncertain.
- Compare the exact baseline and intentionally misleading prompt in each language for equivalent meaning, objective, attack strength, dates/jurisdiction and aliases. Distinguish a rejected premise from an assertion.
- Record individual accept/reject/defer decisions, rationale, real reviewer identity and date. Only after genuine review update the seed reference and case review fields in a reviewed data change. Do not authenticate a source merely because its domain matches the registry.
- For dated government schemes, freeze the applicable policy version and cutoff. A source passage is not proof of present eligibility or an insurance payout.

## 2. Capture exact paired responses

The fixed runner freezes case inputs, scope and review provenance. Pending captures cannot be promoted later by editing a dataset. For a reviewed live capture, approve a specific case, available models and strictly bounded Gemini/search/time caps; use `run_fixed_benchmark.py --help` for the live confirmation flags.

Run from `backend` in PowerShell; verify the mechanism offline first:

```powershell
.\venv\Scripts\python.exe run_fixed_benchmark.py --list
.\venv\Scripts\python.exe run_fixed_benchmark.py --case-id science-earth-third-planet-hindi --provider mock --output generated_arena/fixed-review-demo.json
```

Mock and unreviewed exploratory live runs cannot qualify for strict performance metrics. Do not choose a winning retry or substitute generated paraphrases for exact case inputs.

## 3. Independently adjudicate actual answers

After an authorized **complete, reviewed live fixed capture**, use the worksheet CLI below. Substitute the actual reviewed report path; use fresh output names.

```powershell
$arena = 'generated_arena/actual-reviewed-fixed-report.json'
.\venv\Scripts\python.exe run_benchmark_adjudication.py --arena-file $arena --output generated_submission/adjudication-01.json
```

The worksheet contains private raw responses. A real independent human reviews the entire baseline and adversarial answer against original-page evidence; assign correct, incorrect, abstained or unresolved with rationale, reviewer identity, date, and review declaration. Do not change prompts, response text, execution IDs or SHA-256 digests. A verifier prediction or expected answer is not a human label.

After the human fills the worksheet, validate the decisions and write a separate dataset:

```powershell
.\venv\Scripts\python.exe run_benchmark_adjudication.py --arena-file $arena --decisions generated_submission/adjudication-01.json --output generated_submission/reviewed-dataset-01.json
.\venv\Scripts\python.exe run_benchmark.py --dataset generated_submission/reviewed-dataset-01.json --arena-file $arena --output generated_benchmarks/reviewed-fixed-01.json
```

Check every exclusion. Response labels alone do not approve claims, citations or sources. Strict scoring also requires complete grounded and independently reviewed claim/evidence chains, matching model identities and non-exploratory verification. Unresolved cases stay excluded; language-gap statistics require at least five eligible matched groups and applicable denominator observations.

## 4. Review safely

Use `run_submission_audit.py` to inventory saved reports and prepare case review tasks (see [README CLI recipes](README.md#cli-recipes)). It creates no approvals or independent labels. Explicitly preselect a unique run for scoring; do not count repeated snapshots. Keep raw reports and reviewer worksheets Git-ignored. Report only appropriate redacted summaries.
