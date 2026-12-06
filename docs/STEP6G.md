# Step 6G — frontend integration

Mussa-owned frontend changes, prepared with Codex assistance on
`stackmussa/6g-frontend-integration`, based on Step 6F gateway commit
`dd3fd51`. This is an implementation record, not a claim of human review
or live model evaluation.

## Connected surfaces

- The activity page accepts a run ID and reads the owned run, cursor-based
  events, saved trace and run metrics through M1. It merges events by sequence,
  shows current agent and backend-reported progress, and stops polling on a
  terminal run. Users can pause and reconnect. A link from each run opens the
  activity page for that run.
- The existing synthetic activity preview remains available only in demo
  mode. Its stop, retry and approval controls remain local presentation
  fixtures and never call M1.
- The trace displays agent lifecycle, tool/model attempts, retries, fallbacks,
  provider/model, latency, tokens, measured cost and failures when present.
  Missing measurements remain **Unavailable**. The budget panel separates
  measured, reserved, limit and remaining values. It does not authorize work.
- An awaiting-approval run shows the actual pending approval ID's requested
  token, cost, step and tool-call estimates and expiry. Approve/decline sends
  `{approval_id}` to the corresponding M1 action. The UI blocks duplicate
  submission and surfaces stale or failed requests.
- The challenge page loads stored evaluations, restricts cited evidence to
  the selected score's canonical evidence IDs, submits the exact quote and
  a stable challenge ID, and displays Critic status, evidence IDs, original
  decision and optional derived M11 review separately. It never mutates the
  original evaluation or claims semantic paraphrase verification.
- Evaluation reporting reads `GET /metrics/evaluation` and shows history,
  abstention, citation-ID validity and the backend's drift state. Per-run
  retries, fallback, latency, usage and cost use `GET /runs/{id}/metrics`.
  Scoring performance remains unavailable pending the separate evaluation.

## Verification and limits

Controlled frontend tests cover event deduplication, missing telemetry,
approval and decline IDs, and challenge provenance and verdict distinction.
Frontend lint, TypeScript check, unit suite and production build were run in
the isolated publication worktree using the existing local dependencies.
No Groq, hosted inference, Kaggle, Ollama or training request was made.

Real model end-to-end acceptance, cross-browser/manual accessibility review,
the other session's Step 6D evaluation, and reciprocal human review remain
open. Historical evaluation reporting uses the latest 100 stored records
available from M1. The backend currently reports scoring performance as
unavailable and drift as insufficient when the sample is too small.
