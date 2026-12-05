# Step 6F — M13 AgenticOps backend status

## Implemented

The M3 workflow now writes bounded M13 trace entries into its durable M2 workflow record. Each wrapped M6, M7, M8, M9/M10, M12, M11 and M2 operation records a stage name, start time, completion or failure, latency and a safe error type. These entries describe M3 service calls. They do not establish individual M8 or M10 model calls. The trace survives a process restart with the run. Replay reads the stored record and makes no provider call. M1 exposes owned `GET /runs/{run_id}/trace` and `GET /runs/{run_id}/metrics` in addition to the existing status, events, challenge and approval routes. M13 fields are defined in `shared/agentops.py`.

The trace response has `current_agent`, progress, entries and budget. Unknown input tokens, output tokens and cost are `null`. The metrics response reports observed run latency and score abstention rate when available. Model output validity, citation validity, scoring performance and drift remain unavailable or `insufficient_data` without an evaluated history. It never invents benchmark results.

The M3 wrapper counts attempted top-level tool calls and execution steps before dispatch. A call fails before dispatch when either configured limit is exhausted. This is per-run and sequential inside the existing workflow executor. The existing owner approval and challenge routes remain in place.

## Runtime budget blocker

**Strict token and cost enforcement is not resolved.** M10 has Ollama usage counters and M5 has provider usage on successful hosted responses, but the current M9 and M10 response contracts do not relay complete usage for every attempt and failure to M3. M3 cannot reserve a guaranteed token or cost maximum for all M8/M10 calls, reconcile retries and fallback, or stop an in-flight request at a measured limit. The preflight approval remains an estimate. Measured fields stay null and the accounting status is `unavailable`. Do not describe this as full budget safety or production acceptance.

## Step 6G contract

- `GET /runs/{id}` returns the owned run with `events`, `trace`, `usage`, `budget_approval` and `challenges`.
- `GET /runs/{id}/events?after=N` returns events after a sequence number.
- `GET /runs/{id}/trace` returns the stored trace and current agent. `reconstruction=stored_events_only` means no work is rerun.
- `GET /runs/{id}/metrics` returns available run metrics and explicit missing-data fields.
- `POST /runs/{id}/approve`, `/decline` and `/challenge` retain the Step 6E contracts.

All public reads first resolve the authenticated owner through M2. The frontend should display `null` and `insufficient_data` as unavailable measurements and keep estimated budget values separate from measured use.

## Verification and next work

Focused Step 6F tests validate persistence serialization, reconstruction and explicit missing metrics. Existing Step 6E/M3 workflow tests are run only where needed to detect contract regressions. This work makes no Groq or other hosted inference request. Complete usage propagation and conservative reservations before claiming the Step 6E blocker resolved. Live integrated verification and evaluation data remain pending.
