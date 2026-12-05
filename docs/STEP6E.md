# Step 6E — M12 Critic and guardrails (implementation record, 2026-12-06)

## Implemented

- M12 `POST /check` accepts bounded claims, cited evidence and the M3 `EvidenceSnapshot`. The snapshot validates each nonsynthetic evidence ID, exact chunk quotation, source URL, card metadata and corpus date before checking a claim. The service requires the existing internal `X-Workflow-Token`. Results are `defend` for an exact extractive claim in cited evidence, `reject` for unavailable/synthetic citations or a false quotation, and `insufficient_support` when the excerpt does not contain the claim. This intentionally does not infer semantic support from paraphrases.
- Retrieved text remains data. M5 sanitizes fetched content; M12 applies the same sanitizer before it can defend a claim and never executes source instructions. M8/M10 prompts mark evidence as untrusted. M12 has no model or external-tool access. M3 sends requests only to configured internal service origins; the public challenge route is owned and authenticated through M1/M2. M1 already limits request bodies to 64 KiB and rate limits requests. M12 and challenge fields have length/count bounds; malformed requests return the existing safe error contract.
- During Discover, M3 sends M8 Skeptic objections to M12 before M11. Only defended objections with matching canonical IDs enter `DecisionInput.objections`. M8 retains its maximum three rounds per candidate. M11's deterministic score and verdict rules are unchanged. Validate and What-if continue to use their evidence-backed M9/M11 path; an owner can challenge a completed result from either workflow.
- Challenge results are appended to the owned completed run as immutable `ChallengeRecord` entries. They contain the request UUID, idea/version, question, objection, evidence IDs, Critic status, timestamp and optional M11 recomputation. The original stored evaluation and verdict stay immutable. Reusing a challenge UUID with the same request returns the saved result; changing the request yields 409. M2 permits only this append-only change on a completed run. `GET /runs/{run_id}` exposes the records for later M13 tracing and frontend display.
- M3 uses a configured preflight estimate of tokens, tool calls, steps and hosted cost. If an estimate exceeds the corresponding limit, it saves `awaiting_approval` and does not start expensive work. The owner can approve within 15 minutes or decline; wrong-owner, stale or repeated actions fail. The approval event and decision are saved with the run. Deep or paid search remains disabled in this workflow.

## M1 contracts for Step 6G

All public routes require the existing user session. IDs are UUIDs. `GET /runs/{run_id}` returns the existing `ProductRun` plus `budget_approval` and `challenges`.

| Operation | Request | Response and behavior |
| --- | --- | --- |
| `POST /runs/{run_id}/challenge` | `{challenge_id, idea_id, version, question, objection:{dimension,claim,evidence_id,quote}}` | `ChallengeResult` with `status` (`defend`, `reject`, `insufficient_support`), supporting IDs, immutable `original_decision` and optional deterministic `reviewed_decision`. The objection must cite the result's evidence snapshot. A defended objection is applied by M11 only. |
| `POST /runs/{run_id}/approve` | `{approval_id}` from `budget_approval` | Updated `ProductRun`; if in `awaiting_approval`, resumes the owned run. |
| `POST /runs/{run_id}/decline` | `{approval_id}` | Updated cancelled `ProductRun`; no work starts. |

The `challenge_id` must be stable across client retries. A rejected or insufficient challenge has no reviewed decision; the original verdict remains visible. A defended challenge produces a derived review, not a new approved idea version. The frontend should show this distinction. Existing request errors use 401/403/404/409/413/422/429/503, as applicable.

## Configuration and limits

`docker-compose.step5.yml` wires the M12 service, the shared internal workflow token and M3's `M12_TOKEN_BUDGET` (default 6000), `M12_TOOL_CALL_BUDGET` (30), `M12_STEP_BUDGET` (15) and `M12_COST_BUDGET_USD` (0.05). Estimates are currently 3072 tokens for Validate/What-if or 5376 for Discover, 25 tool calls, 12 steps, and 0.01 USD when hosted fallback is enabled. Approval allows that estimated work; no paid usage is implicitly authorized.

**Remaining blocker:** these estimates are admission checks, not measured per-call token/cost counters. The current M9/M10 response contracts do not return complete usage to M3. A model request could exceed the estimate. Strict live per-run token/cost accounting and in-flight budget stops therefore remain unverified. The existing M5 hosted fallback has its separate call cap and quota controls. This limit must be resolved before claiming full budget enforcement or production acceptance.

Step 6F added durable run traces and top-level tool/step counts. It did not remove this token/cost blocker. See `STEP6F.md`.

## Focused verification

`python -m pytest -q tests/test_step6e_critic.py tests/test_verdict_engine.py` → **32 passed**, one Starlette TestClient deprecation warning. `python -m pytest -q tests/test_step5_workflow.py` → **11 passed**. Controlled checks cover exact supported and unsupported claims, canonical snapshot tampering, an instruction-bearing canonical source, internal token protection, accepted objection recalculation through M11, owner-only challenge with idempotent durable record, completed-run immutability, approval/decline and wrong-owner/repeated approvals. No live model, hosted API, Docker or browser run was made for Step 6E.

Codex assisted with the implementation. Nisar owns M12 and M3 integration. Mussa owns M1. Both need to review shared contracts. The counts above are historical backend results. Live integration, public gateway verification and reciprocal human review remain open.
