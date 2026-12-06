# Step 6F — M13 AgenticOps and runtime budgets

## Implemented

M3 stores bounded lifecycle and downstream model-attempt entries in each M2 workflow run. M10 reports provider, model, retry/fallback, output validity, latency, and available input/output tokens for local score and generation attempts. M5 preserves missing hosted usage as null instead of zero. M8 and M9 relay nested attempts to M3; M3 records each attempt ID once and does not count the enclosing service call as a model attempt. Configured per-million-token rates produce cost when both token counts are available. Missing counters or rates remain null. Failed calls retain the full reservation even when some attempts were observed.

M3 reserves the maximum of two bounded M10 attempts per scoring/generation request before dispatching M8 or M9. The Ollama readiness response must confirm the local provider, context at most 2048, output at most 256, matching configured rates, and disabled hosted fallback. If this ceiling cannot be verified, the workflow fails before a model call. Hosted fallback is disabled for strict-budget workflows because its cost ceiling is not guaranteed. M3 enforces per-run token, cost, top-level tool-call and step limits. It pauses for owner approval when the conservative preflight estimate exceeds a limit. Decline cancels the run. M2 compares workflow revisions under a row lock to reject concurrent or duplicate saves that could overwrite accounting.

M1 exposes owned `GET /runs/{id}/trace`, `GET /runs/{id}/metrics`, and `GET /metrics/evaluation`. The latter reads stored M2 evaluation snapshots. It reports abstention and citation-ID validity, plus a recent-versus-prior abstention drift signal when at least 20 evaluations exist (10 in each window). Smaller histories explicitly return `insufficient_data`. Scoring performance remains unavailable without a suitable reference benchmark. Trace replay reads stored facts only and never reruns a provider.

## Verification

- Controlled Step 6D/6E/6F, M1, M3, M10 and M2 tests: **65 passed**. They cover local retries, hosted fallback metadata through a stub, missing usage, owner approval and decline, bounded reservation/reconciliation, failed-call reservation retention, revision conflict, authenticated evaluation history, and unchanged M11 decisions. No hosted inference request was made.
- Step 6B clean-checkout synthetic fixture tests: **16 passed**.
- Isolated Step 6C checkout foundation command: **242 passed, 9 skipped**; Ruff and MyPy passed after training-source CI corrections. These results precede the final dependent stack replay and GitHub Actions run.
- Final clean Step 6F stack foundation command: **268 passed, 9 skipped**; Ruff and MyPy passed across all required source paths. This is local verification pending GitHub Actions.

## Limits and Step 6G contract

The provider may fail before returning counters; M3 then keeps the entire reservation and reports partial/unavailable measurement. A provider that cannot guarantee the configured output bound is refused. Cost rates default to zero for local API inference and must be configured when nonzero local costs are to be charged. Hosted inference remains unavailable to strict-budget runs. This work does not establish live Ollama evaluation quality, production load behavior, or a scoring-performance benchmark.

`GET /runs/{id}` retains owned events, trace, usage, approval and challenge records. `GET /runs/{id}/events?after=N` and `GET /runs/{id}/trace` support display without rerunning a workflow. `POST /runs/{id}/approve`, `/decline`, and `/challenge` retain the Step 6E contracts. The frontend should show null metrics and `insufficient_data` literally as unavailable.
