# Sach-Check AI Arena

- Work on a feature branch. Inspect Git status first, preserve local edits and existing behavior, and avoid switching branches, staging, committing, pushing or merging without authorization.
- In `backend`, CLI runners connect engines, provider adapters, Pydantic schemas and core settings. The pipeline runs from attacker prompts through target responses, atomic claims, retrieval, source assessment and verification. Preserve provenance, model identity, review gates and attempt budgets across stages.
- From the root in PowerShell run `Set-Location backend`, then use ` .\venv\Scripts\python.exe` with a runner such as `run_verification.py --help`. Validate with the same interpreter using `-m pytest -q`, `-m compileall -q .` and `-m pip check`. Run `git diff --check` too.
- Default to offline tests and mocks. Only call live services within explicit budgets. Count attempts including retries and fallbacks. For the Module 6 smoke run use saved inputs, one attempt per grounded claim, two total, no retries, fallback, searches or upstream regeneration. Stop on a permanent 400. Never replay a spent attempt without authorization.
- Keep keys in local environment settings. Never print secrets or stage real env files or reports. Use placeholders in .env.example.
- Preserve inputs. Write separate UTF-8 JSON reports under the corresponding ignored `backend/generated_*` directory using existing atomic writers. Keep partial results and distinguish snippets from authenticated page content.
- After each module report checks, limitations and API usage. Supply exact PowerShell commands for explicit Git staging, staged diff review, secret scanning, commit and push. Stop on failed checks.
