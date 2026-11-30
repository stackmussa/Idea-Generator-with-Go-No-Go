# M3 Step 2 runtime

Nisar IG-09. This is one-process background execution with bounded calls and
basic Redis run status, not a production queue, multi-agent workflow or AgenticOps.
States: queued -> fetching -> retrieving -> scoring -> completed; failure goes
to failed. Default whole-run deadline is 12s (WORKFLOW_TIMEOUT_SECONDS, max 60).
Each internal HTTP client has a 3s timeout and never follows redirects. There are
no automatic retries, budgets, approvals or selective reruns in this foundation.

POST /runs accepts shared.workflow.WorkflowInput with the M2 profile and kind.
GET /runs/{id} requires the owning X-User-ID asserted by the trusted internal
gateway. M1 ignores any external X-User-ID and obtains the user through M2's
authenticated /profile. Internal M3 is not host-published and must not be exposed
directly. Final network policies/service authentication remain later work.

Redis URL defaults redis://redis:6379/0; run keys ig:run:<UUID>, TTL 1 hour.
No bearer tokens/passwords are stored with runs. Inputs are not persisted.
Runs left incomplete beyond the execution deadline plus 5s after a crash are
reported failed on read, not silently resumed. A process restart does not restart
work. Graceful shutdown cancels active tasks and records failure. Capacity is 20
active tasks/process; this is a foundation bound, not distributed scheduling.

Every demo run calls M5 /fetch for example.com/step2-demo, M6 /search, and M10
/score for one dimension. It returns mock=true and stage=step2_foundation, with
synthetic evidence markers, never a verdict or a purported generated idea list.
Discover and Validate have distinct validated inputs but share this demo pipeline.
An empty retrieval produces an abstaining mock score. M11 is not implemented.

Service URLs: TOOL_SERVICE_URL, KNOWLEDGE_SERVICE_URL, SCORER_SERVICE_URL. /health
checks the process; /ready checks run storage. Actual service invocation failure
records a safe failed run rather than an invented success. Full dependency
integration is checked with the Step 2 smoke test, not inferred from /ready.

The dependent feature PR follows M5 -> M6 -> mock M10 -> M3/integration. Mussa must
review before any of Nisar's PRs merge. The existing AI-use log records progress.
