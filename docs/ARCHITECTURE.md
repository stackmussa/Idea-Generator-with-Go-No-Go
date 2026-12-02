# Architecture foundation
Current status: Step 5 has local implementation and controlled-provider tests for M3/M8/M9/M10/M11, persistence and UI. Windows native Ollama serves the exact Qwen2.5 1.5B Q8_0 tag to a small M10 adapter container; the original BF16 adapter remains optional and its full inference remains unverified. Live workflow acceptance is in progress. See [Step 5](STEP5.md) for measured results and outstanding gates. The module table describes the complete target; later-phase capabilities are not all implemented.

| Module | Responsibility and communication |
|---|---|
| M1 | UI + gateway: only public entrance; authentication, validation, rate limits, SSE events, approval, history, comparison. Calls M2/M3; UI never calls models/scouts. |
| M2 | Routes/services/repositories; Postgres migrations for users, profiles, ideas, versions, verdicts, scores, approvals, traces index, conversations. Redis TTL caches include idea, profile, rubric, engine and model versions. |
| M3 | Testable Discover/Validate state machines; parallelism, deadlines, bounded retries, incremental recomputation, budgets and approval pause. |
| M4 | Scheduled/on-demand scouts from 3+ public sources; all fetching through M5. |
| M5 | Only external egress; allow-list, official API clients, robots/terms, backoff, per-source rate limits, cache, User-Agent, sanitization. Also proxies hosted model calls; no direct external calls by M9/M10. |
| M6 + M6i | RAG and idempotent ingestion; Postgres cards/source metadata, vector chunks with stable evidence IDs. |
| M7 | Named niche clusters, monthly launch/mention series, trend slopes and gaps; consumes M6, feeds M8/M9. |
| M8 | Ideator, Gap Analyst, Skeptic; maximum 3 debate rounds; cite gaps, drop evidence-defeated ideas. |
| M9 | Four parallel scorers: demand/pain, competition/differentiation, feasibility, risk; six dimensions including learning allocated explicitly in future rubric contracts. Computed features + M10 judgment; abstain without evidence. |
| M10 | Separate scoring container, POST /score; strict JSON validation, one retry, hosted fallback via M5 and trace. Never decides verdict. |
| M10t | Later offline GPU training, evaluation, standard LoRA and versioned unquantized artifact. The original BF16 checkpoint remains untouched; the local Q8_0 inference artifact is separate. |
| M11 | Pure deterministic code, gates then weighted scores/confidence, challenge adjustments, sensitivity and what-if; rules from ConfigMap. |
| M12 | Evidence checks, input rails, prompt injection defense and budget approval enforcement. |
| M13 | JSONL traces, replay, version registry, budgets/metrics, evaluation harness, freshness/coverage/distribution drift and dashboard. |
| M14 | PR checks, Jenkins delivery/nightly eval, SHA images, scanning, Kubernetes rollout/rollback. |

Discover: M1/M2 -> M3 -> M7/M6 -> M8 debate -> M12 -> surviving ideas -> Validate -> ranked cards.
Validate: M1/M3 -> M6 plus M4/M5 -> four M9 scorers using M10 -> features M6/M7 -> M11 -> challenge M8/M12 -> M11 sensitivity/what-if -> M1; all steps trace to M13.

M11 uses evidence gate (3 independent sources on 2 platforms), hours feasibility, legal/safety blocker, duplicate unless differentiation >=3. Score = sum(weight*score)/5. Confidence = .7*mean confidence + .3*min(1,sources/5); below .5 abstains. Initial thresholds 70/50, first-five floor 1.5. Accepted objections reduce relevant score .5 each (max 1) and confidence .1. Recompute with each weight +/-20%, redistribute proportionally, plus least confident score +/-1. Clamp dimension values to valid range; ties and challenge-confidence cap need explicit contracts before implementation. BORDERLINE is a stability field. What-if creates a new idea version and reruns affected scorers.

Recommendation: Python 3.12/FastAPI/Pydantic services; React/TypeScript UI later. Postgres application data + Redis cache + Qdrant vectors. Six images is a minimum; final delivery requires each module's own Dockerfile/deployable unit. M1/M2 are development foundations, not a complete production deployment.

2026-11-29 decision: the user adopted FastAPI and Pydantic as backend/validation
standards. M1/M2 models live in `shared/contracts.py`; common HTTP errors in
`shared/api.py`. See `schemas/README.md` for endpoints and assumptions. Opaque
Redis sessions avoid JWT refresh/revocation complexity. M2 owns persistence/auth;
M1 uses HTTP boundaries. Nisar review remains required before merge; no all-module
contract freeze or Nisar service implementation is claimed.

Every service: /health (process), /ready (dependencies), structured errors, validated JSON from shared schemas, request/run IDs, timeouts. Public/internal APIs and exact field minimums are transcribed in PROJECT_REQUIREMENTS.md. No duplicated schema definitions.

Kubernetes: idea-validator namespace, gateway ingress/HPA, separate deployments/services, persistent Postgres/vector data, scout/ingestion CronJobs, evaluation and model-import Jobs. Default deny, DNS, explicit service paths; UI only gateway; only M5 public egress. Kubernetes accepting YAML does not prove enforcement. Probes, non-root security, measured resources, RollingUpdate maxUnavailable=0, SHA tags and rollback required.

## Mussa Step 2 implementation checkpoint (2026-11-29)

M1 validates and forwards the reviewed account/profile/idea routes to M2. M2 has
SQLAlchemy repositories, Alembic migrations, Argon2id credentials, opaque Redis
sessions, versioned profile caches and owner-scoped idea versions. Compose app
profile starts a one-shot migration then M2 then M1; only M1 publishes a host
API port. Data stays in existing Postgres/Redis volumes. /health is liveness;
M2 /ready verifies migration head, SQL and Redis; M1 /ready verifies M2.

The user reports contract acceptance by both teammates. Local verification:
73 tests with real Postgres/Redis and container restart/outage scenarios. This
is Mussa's own service path, not the later joint mock/AI workflow. Nisar's module
implementations, all-module contract freeze, UI and final Kubernetes rollout
are not claimed. See service READMEs and the AI/progress log for the handoff.


## Nisar Step 2 implementation checkpoint (2026-11-30)

Mussa PRs #5/#6/#7 are merged. The dependent Nisar feature PRs add separate M5,
M6, mock M10 and M3 images. Compose profile step2 exercises M1 -> M3 -> M5/M6 ->
mock M10 -> M1 using synthetic data. M1 uses M2 authentication and owner checks;
only M1 exposes a service port. The M1 app profile remains usable on its own.

M5 bounds allow-listed requests, DNS targets, time, size and per-process rate;
mock mode is default. M6 owns its knowledge schema/Alembic version table and
actual basic PostgreSQL retrieval, leaving M2 tables/migration history intact.
Qdrant readiness establishes the vector service boundary; no embedding/upsert
or vector search is claimed. M10 implements only the validated mock /score API.
M3 uses one-process bounded tasks and Redis TTL status, not a durable distributed
queue. Interrupted runs fail on read after their deadline; they are not resumed.
Service READMEs describe limitations. No source connectors, training, advanced
AgenticOps, M11 verdicts or Step 3 work are implemented by these changes.


## Nisar Step 3 evidence path

The explicit Compose evidence overlay adds live M5, a repeatable M4/M6i ingestion
job and hybrid M6. Public Hacker News Firebase, GitHub REST and Stack Exchange
metadata are fetched only through M5. M5 handles robots, exact allow-lists,
public DNS/TLS pinning, rates, bounded cache/time/retries and text cleaning.
Ingestion deduplicates normalized URLs/content, preserves provenance in knowledge.origins,
and stores exact overlapping chunks in knowledge.chunks, independent of M2.
Corpus-trained normalized LSA vectors are indexed by deterministic generation
in Qdrant; BM25 and vector candidates are fused and reranked before returning
existing EvidenceItem contracts. Supplied source tags support filters; no M7
niche classification or trend/gap analysis is inferred from them.

Default Step 2 remains mock/basic, with synthetic-only runtime retrieval. The
hybrid service is internal and opted into explicitly. See ADR 004 for limitations
and jobs/ingestion/README.md for policies, snapshots and repeatable commands.


## Mussa and shared Step 3 implementation checkpoint (2026-12-01)

M7 is a separate service/image with rule-based named niche classification,
complete-month publication series, least-squares slopes and conservative
rising/flat/saturated/insufficient_data labels. Explicit quoted need signals
produce cited investigation candidates. M8 idea generation is not implemented.
M7 reads M6's stable, paginated canonical cards and stores snapshots, niche/card
relationships and monthly statistics in its own niche_analysis schema.

M1 POST /niches/analyze authenticates via M2 and forwards validated inputs to M7.
M7 publishes versioned content-hash-bound labels to M6; knowledge.classifications
keeps them separate from source tags. M6 joins only current labels for niche
filters, rebuilding its matching vector generation as needed. The evidence
stack adds no public internal ports or external M7 calls. All outputs retain
corpus revision, member IDs and exact chunk citations for the shared lineage gate.
Current evidence is a biased one-time sample, so no market-trend certainty is
claimed; sparse real trends abstain even though controlled trend tests pass.

## Step 4 web client

`services/web_ui` adds React/TypeScript with Vite and plain CSS. Its same-origin
`/api` proxy reaches only the existing M1 gateway. Memory-only bearer sessions,
Zod boundary validation, safe error mapping and explicit demo-mode fetch guards
preserve service boundaries. The user's follow-up authorizes M1
POST /evidence/search, a bounded authenticated facade over canonical M6 search.
The evidence overlay selects internal knowledge-live; browsers never call M6
or pass it bearer credentials. No AI/verdict algorithm was introduced.
The same revision sets registration passwords to 8–128 characters plus a special
character and profile writes to 5–20 skills. Legacy accounts/profiles remain
readable. Searchable grouped selectors store custom labels only per student.

The UI covers U1–U10 layouts while Step 5–6 outputs remain visibly unintegrated
or use isolated `ui-preview.v1` presentation fixtures. The route/API/readiness
inventory and draft future producer/consumer contracts are in UI_INTEGRATION.md.
Deployment, real workflows, training, critic, approvals and telemetry remain
their revised later milestones; interface completeness does not imply backend
or human review completion.
