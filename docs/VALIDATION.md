# Validation report - 2026-11-29

## Qwen 3B migration checkpoint — 2026-12-04

Local backend/retrieval suite: 209 passed, 9 service-dependent skips. Frontend
lint, production build and 37 component and contract tests passed. Ruff, mypy
and Compose configuration validation passed. Controlled provider tests verify
artifact substitution rejection. The exact local Ollama 3B install was
verified independently against registry metadata. The model-only cold JSON
smoke passed once WSL was stopped. A subsequent model-only run also passed three
warm JSON probes. A focused real M10 scoring request was rejected on both
attempts for invalid abstention fields. The schema now distinguishes supported
scores from abstentions, with controlled tests passing and live recheck pending.
The superseded 1.5B weights were removed. Three local
browser regression tests passed, with two opt-in live cases skipped. Live model
browser workflows and corpus semantics remain pending. See [Step 5](STEP5.md)
for timings and limitations.

| Check | Result | Evidence / limitation |
|---|---|---|
| Official PDFs | Passed | Complete 6-page description and 8-page guide extracted and read; preserved source originals |
| Git | Passed | status, remote, index, diff --check; no commits on main |
| GitHub | Passed | stackmussa authenticated, owner admin/push; malik-nisarahmad push access verified; initial remote empty |
| Python project | Passed | Python 3.12.10; .venv created; pip dependencies installed; pip check no broken requirements |
| Ubuntu | Passed | WSL2/systemd; user-local Python 3.12.16, pip 26.3, project venv dependencies and checks pass |
| Docker Windows/Ubuntu | Passed | Native Linux Docker CLI and server after user enabled integration; Engine 29.9.3 |
| Compose | Passed | config --quiet; up -d --wait; network and three persistent named volumes created |
| PostgreSQL | Passed | pg_isready accepting connections |
| Redis | Passed | redis-cli ping -> PONG |
| Qdrant | Passed | HTTP /readyz -> all shards are ready |
| Kubernetes | Passed | Kubernetes 1.37.0 node Ready; sample web deployment rolled out |
| Service networking | Passed | client wget http://web:8080 -> ready |
| NetworkPolicy | Passed smoke test | Baseline client success; deny-client-egress applied; same external request timed out; tools control success; internal service still returned ready |
| Config validation | Passed | 6 YAML documents/files parsed and verdict JSON weights/threshold invariants; script ruff check passed |
| Actions/Jenkins | Local foundation checks passed | Hosted Actions run and Jenkins execution not performed; full application pipeline pending |
| Secret exclusion | Passed scope check | .env and .venv ignored; local index contains only original empty readme; no committed local history. Not a full repository security scan |
| Container security | Passed critical gate, HIGH findings remain | Selected images scanned: zero critical; 7/2/54 high in Postgres/Redis/Qdrant; see SECURITY_SCAN.md |

Initial Kubernetes container exited 137 with OOMKilled=false; API connection refused. Restarted existing profile successfully. Attempt to change memory was rejected (requires cluster deletion); no deletion performed. Calico initial missing nodename errors resolved after startup/restart. One external baseline timed out; retried successfully before policy test. No policy success inferred from that initial failure.

State left behind: Docker Desktop running; Minikube profile and isolated smoke workloads running; Compose services stopped with volumes retained; .env generated locally with random DB secret, ignored; Windows Python 3.12 and GitHub CLI installed; .venv populated. Original .git index staging preserved; new work unstaged. No commits, pushes, merges, visibility/protection/permission changes or model weights/data downloads.

## Completion pass
Updated images were revalidated: PostgreSQL 17.12 query/pg_isready passed, Redis PONG, Qdrant readiness passed. Compose stopped afterward; cluster restarted. Windows and Ubuntu mypy/ruff/config checks and pip check are run before publication. Trivy source secret scan had no findings. Ignored .env and local report artifacts are not staged.

Repository-local Git identity configured from verified GitHub account, using noreply email. Setup issue #1 records work. Owner approved initial main push and protection. Current hosted results are available at https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/actions ; no historical pending status above should be interpreted as the live GitHub state.

Jenkinsfile provides checkout, SHA-tagged infrastructure build/critical scan and foundation validation. A Jenkins controller/agent with Docker and Python 3.12, registry credentials and cluster credentials must be provisioned when delivery is implemented. No Jenkins run is claimed. Full application CI/deploy/nightly evaluation deliberately waits for real services and labelled baselines. GitHub Projects inspection is optional and unavailable without read:project scope; no scopes expanded.


## Shared Step 2 acceptance — 2026-11-30

Mussa's #5-#7 and Nisar's #12-#15 are merged under protected checks. Codex reran
107 tests successfully with real Postgres/Redis/M1/M2/M3/M5/M6/mock M10 services;
Ruff and mypy (41 sources) also passed. Both mock Discover and Validate workflows
completed through the authenticated gateway, returned synthetic evidence and
explicitly mock scores, and denied invalid credentials. Unit tests additionally
cover owner scoping, bounded timeouts, safe failures and interrupted run status.
Fresh CI passed after each dependent branch update; no protection was bypassed.

This satisfies Step 2's two shared tasks: service connection through the agreed
contracts and a basic end-to-end test with mock data. Run the documented Compose
step2 profile and set STEP2_GATEWAY_URL plus the existing database/test URLs to
repeat the real-container suite. Results do not verify real evidence collection,
model quality, final verdicts, product UI or later-stage deployment. No second
physical laptop was tested. Reviews performed by Codex through saved accounts
are recorded as AI-assisted in the existing AI-use log.


## Step 3 joint technical acceptance - 2026-12-01

134 tests passed with actual services, including the collected 1546-card,
three-source corpus. The gateway/M7/M6 path produced named niche memberships,
monthly series and cited gap candidates; all memberships, monthly counts,
source URLs and exact chunk quotes were checked against stored cards. Saved SQL
analysis snapshots and repeats agreed. Derived-niche retrieval and stale-label
invalidation were verified; M1/M2 and Step 2 mock regressions still pass.
Ruff/mypy (67 files), pip check, configuration/Compose and whitespace checks pass;
M7 image health/readiness and the Trivy critical gate pass.

Current sample: 1185 classified, 361 unclassified, one single-observation cost
candidate. Sparse trends correctly return insufficient_data. Synthetic tests
cover rising/flat/saturated branches. Counts and citations passing do not verify
market demand or future growth. Source/relevance-label bias remains documented
in eval/README.md. Local implementation is ready; publication/review/merge are
separate workflow gates and have not been presumed complete.


## Step 3 protected review and merge - 2026-12-01

The user authorized the remaining counterpart reviews and merges. PR #18 was
reviewed through stackmussa and merged first; PR #20 was updated with main,
rechecked, reviewed through malik-nisarahmad and merged second. All required
foundation/image-security/secret-scan checks passed at the merged heads. Strict
main protection, one counterpart approval and admin enforcement were preserved.
The dependency update changed no implementation relative to the tested tree.

Fresh acceptance rerun: 134 tests passed with real Compose/Postgres/Redis/Qdrant
and the 1546-card/three-source corpus; Ruff and strict mypy (67 sources) passed.
The existing Starlette/httpx warning remains non-failing. GitHub issues #17/#19
are closed by the feature merges; local main is synchronized. No later-stage
implementation or unrelated local file publication was included.

Reviews were explicitly identified as Codex-assisted account reviews. They do
not assert independent personal manual review or validate market demand,
production retrieval quality or the AI-authored relevance judgments. Those
limitations remain documented; Step 3 publication/review/merge is now complete.

## Step 4 local UI verification — 2026-12-01

The complete web client is in `services/web_ui`; run commands and limits are
in its README, with route/API/ownership details in `docs/UI_INTEGRATION.md`.

| Check | Observed result |
|---|---|
| Frontend TypeScript and production build | Passed; compiled bundle about 445 kB JS / 133 kB gzip and 47 kB CSS / 10 kB gzip |
| ESLint (including React hook rules) | Passed |
| Vitest / Testing Library | 27 passed: canonical shape/bounds, safe errors, 401 events, demo fetch/account guards, same-origin credential boundary, profile checks, escaped evidence, navigation, profile-service login failure and fixed fixture consistency |
| Chromium Playwright | 4 passed: responsive/axe route matrix, keyboard/theme/demo interactions, network failure, real gateway journey |
| Route and responsive coverage | 18 routes × 2 themes × 360/768/1024/1440 = 144 route/viewport/theme visits; no horizontal document overflow or client runtime errors detected |
| Automated accessibility | 72 axe scans (all 18 routes at 360/1440, both themes), no detected WCAG A/AA tagged violations; dialog focus/Escape and verdict tab keyboard navigation also checked |
| Synthetic-mode isolation | No `/api` calls in route matrix or interactive demo flow; no automatic demo on network error |
| Real UI integration | Register/login; create/update/retrieve profile; save draft/version 2; append version 3 from history; two-draft text comparison; real M7 analysis and citation drawers; evidence search disabled; logout/re-login persistence; refresh clears memory session |
| Screenshot evidence | 24 synthetic/public images in ignored `output/step4/screenshots`; desktop dashboard/landing, mobile verdict/activity and initial in-app preview visually inspected |
| Backend regression with real dependencies/corpus | **134 passed**, Postgres/Redis/Qdrant plus existing 1546-card corpus; includes cache outage/recovery and M7 citation lineage |
| Python lint/types | Ruff passed; strict mypy passed (64 source files); frontend excluded from Python source discovery |
| Configuration and whitespace | Existing foundation YAML/verdict checks and Git whitespace checks passed |
| Runtime dependency advisories | `pnpm audit --prod --audit-level high`: no known vulnerabilities found |
| New UI source secret scan | Existing Trivy 0.76.2 secret scan exited 0; dependencies/builds/reports excluded |

The actual browser flow exercised real responses through M1. It did not call
the internal M6 search route or run mock `/discover`/`validate`/`runs` as real
AI features. M7's conservative insufficient_data trends remain visible.
Test accounts use generated identities; the browser suite removes its exact
account and records through scoped SQLAlchemy cleanup. One account left by an
earlier attempt was cleaned separately using the same strict test-name/date
scope. No user data, corpus, volume or whole table was reset.

The browser pass found and fixed mobile menu visibility under CSS layers,
dialog StrictMode close/focus behavior, route scroll/focus reset, a scrollable
table's keyboard access, inline link distinction, active-sidebar contrast,
demo profile/query-link retention and a zero-count chart bar. The final suite
passed after these fixes and the activity failure/retry/stop preview addition.
The real journey was subsequently broadened to exercise history appends,
two-draft comparison and every returned niche citation drawer. A separate
regression exposed premature login activation before profile retrieval;
activation now waits for that response/404 and the redirect uses profile
readiness, so service failures remain visible and new users reach onboarding.
Direct demo registration/login URLs also disable actions and reject API calls;
both guards have component regressions. The final build/lint/27-test pass includes
these safeguards. The expanded four-test browser suite passed in 51.0 seconds.
Generated recordings/dependencies/screenshots remain outside Git. Automatic
error-page snapshots, traces and videos are disabled to avoid credential capture.

Limits: Chromium automation and selected visual inspection are not independent
human review, a complete manual screen-reader audit, other-browser testing or
production deployment. Future Step 5–6 contracts remain proposed, and real AI,
verdicts, critic, approvals, model training and live AgenticOps are not tested
as available features. Hosted CI and Nisar's PR/contract review are pending
publication; local success must not be reported as hosted CI or team approval.
The existing non-failing Starlette/httpx deprecation warning remains.

## Password/profile/evidence review revision — 2026-12-01

The user's follow-up replaces the previous password/profile bounds and evidence
deferral. Registration now requires 8–128 characters including a special
character, new profile writes require 5–20 skills, and grouped searchable
skill/interest selectors support removable bubbles and per-student custom
labels. Existing account login and legacy profile reads remain compatible.
Authenticated M1 POST /evidence/search reuses canonical M6 search contracts.

- Backend real-service regression: **154 passed**, including Postgres/Redis
  recovery, Qdrant/corpus lineage, registration composition/count boundaries,
  legacy profile compatibility, and new gateway auth/validation/error tests.
- Frontend: **33 passed**; TypeScript/production build and ESLint passed.
- Browser: responsive/keyboard/network checks **3 passed**; the expanded live
  gateway journey **1 passed** with an exactly eight-character symbol-bearing
  password, custom skill and interest persistence, and actual corpus search.
- The 72 route/theme axe scans plus the open mobile dropdown scan passed.
  The mobile dropdown screenshot was visually inspected; all generated images
  remain ignored local output. Demo isolation remains enforced.
- Ruff, strict mypy (65 source files), foundation configuration and whitespace
  checks passed. The existing non-failing Starlette/httpx warning remains.

Only local profile/gateway containers were recreated. Their 37 Linux dependency
pins were checked against the lockfile and reused for the local source-layer
rebuild; canonical Dockerfiles/dependency locks are unchanged for clean CI.
No migration/reset/global skills catalog insertion was performed. Test fixtures
were updated to the new requested rules rather than weakening validation.
These revisions remain local and uncommitted for the user's requested review;
no hosted CI, new PR, counterpart approval or merge is claimed.

## Step 5 local checks — 2026-12-02

Acceptance is **partial**. Actual original-BF16 inference and full live E2E are
**NOT VERIFIED**, rather than passed or replaced with mocks.

- `python -m pytest tests eval/retrieval -q`: **199 passed, 7 skipped**.
  Skips require live Postgres/Redis/gateway/vector services, which remained off
  to preserve RAM. The existing Starlette/httpx deprecation warning is non-fatal.
- New suites cover model substitution/RAM/backpressure/JSON/citation rejection,
  single retry, offline versus abstention, four agents/six dimensions, source
  diversity, bounded debate, actual event order, idempotency, clarification,
  cancellation, restart failure, ownership and immutable persistence.
- `test_step5_gateway.py` exercises real in-process M1/M2/M3/M11 APIs with an
  isolated migrated SQLite database and controlled retrieval/scorer fixtures:
  validation → stored verdict → what-if v2 → history/comparison, cross-user
  denial and stale baseline rejection. It is not a real-model/live-corpus test.
- M11 tests include the official 70.5 example and 69.8667 sensitivity flip,
  inclusive 50/70/confidence/floor boundaries, all gate outcomes, non-finite
  rejection, least-confident perturbation and extractive objection handling.
- Frontend Vitest: **37 passed**. TypeScript, ESLint and the production build
  passed. New tests cover offline-disabled submission, actual intake payloads,
  clarification events and response validation.
- Playwright: **3 passed, 1 skipped**. Responsive/theme/accessibility, keyboard
  and network-error regression checks passed. The real-gateway journey was
  skipped because `UI_LIVE_API` and Docker were not enabled.
- Ruff, strict mypy, foundation configuration and `git diff --check` passed.
  The Step 5 Compose overlay validated with non-secret placeholders; no new
  images were built or scanned, services started, or live DB schemas changed.
- The benchmark preflight recorded NOT_VERIFIED before importing/loading the
  model: only about 2.4–2.5 GiB RAM was free, below the 5 GiB CPU guard. No
  weights or model runtime packages were downloaded/installed. Optional CPU
  and Linux CUDA dependency locks were resolved from package metadata only.

See [STEP5.md](STEP5.md) for package/checkpoint pins, benchmark commands, exact
remaining acceptance work and distinctions between controlled and real results.

### Subsequent user-authorized checkpoint download — 2026-12-02

PASS: original pinned checkpoint download, all ten file sizes/hashes, safetensors
header BF16 dtype/parameter count, original tokenizer chat template and absence
of quantization configuration. Weight SHA-256:
`dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`.
Total cached size: 3,098,973,447 bytes. Temporary ranges were cleaned after success.
Verification report: ignored `output/step5/model-download-report.json`.
NOT VERIFIED: CPU/GPU BF16 forward pass, runtime package compatibility,
generation/scoring quality, latency/memory benchmark and live application E2E.
The model was downloaded to disk without loading it or installing model libraries.

### Runtime installation and requested Docker RAM cap — 2026-12-02

- Installed the pinned CPU runtime into ignored `.venv-model`, separate from
  `.venv`: Torch 2.14.1+cpu, Transformers 5.25.0 and the optional dependency lock.
  `uv pip check` passed. A real 16×16 BF16 CPU operation returned BF16. CPU
  capability reports AVX2; CUDA is unavailable. This is not full model inference.
- Created the previously absent user `.wslconfig`: 2 GB RAM cap, four CPUs,
  1 GB swap and `autoMemoryReclaim=dropCache`. Docker reports 1,998,118,912 bytes
  usable VM RAM and four CPUs. This setting applies to all WSL 2 distributions.
  No other distro was running when the required shutdown/restart was performed.
- Added the opt-in laptop Compose overlay, applied last. Six current application
  images built successfully from their canonical Dockerfiles, one at a time.
  The additive `0002_step5` migration applied without resetting existing data.
- All eleven app/data containers started healthy within the cap. Observed
  combined container memory after the real browser journey was about 0.82 GiB;
  later idle usage was about 0.60 GiB. No OOM kill or automatic restart was
  observed. Profile was given 160 MiB after measured authentication use approached
  the initial 128 MiB cap. These are development measurements, not load guarantees.
- Real PostgreSQL/Redis suite: **16 passed**; isolated schemas and disposable
  records were cleaned. Controlled scorer fixtures remain labeled as such.
- Real Docker Step 5 checks: **2 passed**. Model-offline failure is durable,
  owner-only and idempotent with no fabricated evaluations; clarification survives
  an actual M3 restart and resumes. Restart is explicitly opt-in and skipped when
  another user's workflow is active. Test accounts are removed afterward.
- Fixed a completion/status/cancellation race in M3 and removed unbounded
  per-run lock retention. Two regression cases preserve a terminal result when
  the initial read is stale. The rebuilt orchestrator is running.
- Backend/retrieval regression: **201 passed, 9 skipped** when optional live URLs
  are absent. Ruff, strict mypy (83 files), configuration and whitespace pass.
- Frontend: **37 passed**, TypeScript/ESLint/production build pass. Real browser
  journey: **1 passed**, covering accounts/profiles, custom labels, draft/version
  storage, restored draft comparison, niches, evidence search and session
  persistence. No AI inference is claimed by that browser test.
- Six current images (M1/M2/M3/M8/M9/M11) passed Trivy 0.76.2's CRITICAL gate:
  **zero critical findings**. The first DB mirror timed out; the alternate official
  GHCR registry downloaded the fresh DB successfully. Reports' filesystem layer
  hashes match current images. Reports and summary remain ignored under
  `output/security/step5/`. HIGH findings and the unbuilt model-runtime image
  are not covered by this zero-CRITICAL statement.
- Full-model benchmark: **NOT VERIFIED**. The unchanged 5 GiB CPU guard declined
  loading at about 0.94 GiB free host RAM with the capped app running. No model
  dtype/quantization or guard was relaxed. Report: `output/step5/model-benchmark.json`.

Backend containers and the local frontend at http://127.0.0.1:5173 remain running
for review. The UI correctly leaves live AI unavailable without the model. Full
BF16 Discover/Validate/scored what-if E2E and actual counterpart review remain
required for Step 5 completion. No new commit/push/PR/merge was performed.
