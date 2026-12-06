# Idea Generator with Go / No-Go
CS4032 Software Construction and Development. Team: Mussa Raza and Nisar Ahmad.

Status: Steps 1–4 are merged. Step 5 is tracked in [PR #25](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/pull/25) and [Issue #23](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/issues/23). Step 6 is an unmerged draft stack with [integration and acceptance evidence](docs/STEP6H.md) and an [open checklist](docs/STEP6_ACCEPTANCE.md). Local inference defaults to the exact Qwen2.5 3B Instruct Q8_0 Ollama artifact pinned in the base model manifest. The final fine-tuned tag remains experimental. Full live workflow acceptance and reciprocal review are pending. See [current Step 5 evidence, license and commands](docs/STEP5.md).

Current stack: Python 3.12/FastAPI/Pydantic, React/TypeScript/Vite, Postgres, Redis, Qdrant, Docker and GitHub Actions. Fine-tuned 1B–3B serving, application Kubernetes deployment and full Jenkins promotion remain later milestones.

Start with [setup](docs/SETUP_GUIDE.md), [audit](docs/ENVIRONMENT_AUDIT.md), [validation](docs/VALIDATION.md), [architecture](docs/ARCHITECTURE.md), [official requirements](docs/PROJECT_REQUIREMENTS.md), [development workflow](docs/DEVELOPMENT_GUIDE.md), [decisions](docs/decisions), and [AI log](docs/ai-usage-log.md).

Repository: services/ for future deployables; jobs/ for ingestion/training; schemas/ for contracts; config/ for initial verdict presets; eval/ for evaluation plans; k8s/ for initial manifests; docs/ for setup and requirements. Original PDFs are retained.

Prerequisites: Docker Desktop Linux engine, Python 3.12 for service development; Minikube and kubectl for cluster validation; Node 24 and pnpm 11.25.0 for the UI. Copy .env.example to .env only if absent and replace the password locally, then `docker compose up -d --build --wait`. PostgreSQL, Redis and Qdrant bind only to localhost and persist in named volumes. Start the UI separately using [its README](services/web_ui/README.md). `docker compose stop` stops infrastructure.

For the current M1/M2 foundation, see the service instructions below. The owner approved the initial publication and main protection; all subsequent work uses reviewed pull requests. Mussa owns this M1/M2 work; Nisar's modules remain separate.

Security results: [scan report](docs/SECURITY_SCAN.md). Live status: [GitHub Actions](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/actions). Ubuntu now has a separate verified Python 3.12 environment; see setup guide.

M1/M2 shared foundation: [canonical contracts and examples](schemas/README.md).
Use Python 3.12; install `requirements.lock.txt` plus `requirements-dev.lock.txt`.
Run `python -m pytest tests/test_contracts.py tests/test_api_contracts.py -q`.
Contract tests use explicit fixtures. The real M2 service and API tests now cover
accounts, profiles, Redis sessions and idea versions. Run all unit tests with
`python -m pytest tests -q`; real integration tests need the documented test URLs.

Start Mussa's application foundation:

```text
docker compose --profile app up -d --build --wait gateway
```

Gateway API/docs: http://127.0.0.1:8000/docs . Read [M1](services/gateway/README.md)
and [M2](services/profile/README.md) for endpoints, migrations, security controls,
configuration and the real-dependency test procedure. Keep existing .env secrets
local. Stop Minikube first on this RAM-limited laptop. This starts no Nisar
services or joint Discover/Validate workflow. The Step 4 web client runs separately.


Step 2 shared mock integration (reviewed and merged):

```text
docker compose --profile step2 up -d --build --wait gateway orchestrator
```

This retains Mussa's application and adds internal M5, M6, mock M10 and M3.
The knowledge migration uses a separate `knowledge` schema. An explicit synthetic
study card is seeded idempotently; there is no real collection or trained model.
After registering, logging in and saving a profile, authenticated POST /discover
with {"niche":"study"}, or POST /validate with
{"idea":{"title":"Study helper","text":"Study planning"}}, returns 202 and a
run_id. Poll GET /runs/{run_id} with the same bearer token. Results are explicitly
mock foundation results, never GO/NO-GO verdicts or generated idea lists.

See [M3](services/orchestrator/README.md), [M5](services/tool_layer/README.md),
[M6](services/knowledge_base/README.md), [M10](services/scorer/README.md) and
[shared contracts](schemas/README.md). Only the gateway has a public service
port. Stop with `docker compose --profile step2 stop` (volumes are retained).

Run unit tests with `python -m pytest tests -q`. To include the container smoke
test, set STEP2_GATEWAY_URL=http://127.0.0.1:8000 and TEST_DATABASE_URL to your
local test PostgreSQL connection; never commit the password. Existing real M2
checks also use TEST_REDIS_URL and GATEWAY_TEST_URL as documented by M2.


Nisar Step 3 evidence pipeline: see [collection and source policy](jobs/ingestion/README.md),
[hybrid retrieval](services/knowledge_base/README.md), [embedding decision](docs/decisions/004.md)
and [evaluation](eval/README.md). The explicit evidence overlay supports three
public API sources, repeatable ingestion, exact chunk citations, BM25/LSA hybrid
retrieval and reranking. The default Step 2 profile remains a synthetic demo.
Mussa's M7 and the shared evidence integration are reviewed and merged through PR #20; see services/niche_analyst/README.md and the AI/progress log for review provenance.


Step 3 shared analysis: [M7 API, trend rules and verification](services/niche_analyst/README.md).
Use the evidence overlay plus step2 profile to run the authenticated gateway,
M7 and M6 together. POST /niches/analyze returns stored named niches, monthly
observations and exact evidence-linked gap candidates. Source-biased/sparse data
produces insufficient_data; a candidate is not a proven market opportunity.
The collected local corpus has 1546 real cards from three sources.

Step 4 web UI: [run/check/design instructions](services/web_ui/README.md) and
[route/API/readiness matrix, U1–U10 mapping and Nisar handoff](docs/UI_INTEGRATION.md).
From `services/web_ui`, run `pnpm install --frozen-lockfile` then `pnpm dev`;
open http://127.0.0.1:5173 . Demo mode is explicit, labeled and network-isolated.
Evidence search now uses authenticated M1 POST /evidence/search, as authorized
in the user's follow-up. Registration requires 8–128 characters with a special
character. Profile selectors support 5–20 skills, interest suggestions and
custom per-student entries. Future contracts are drafts for counterpart review, not
live API claims. Progress and publication/review status remain in
[the existing AI/progress log](docs/ai-usage-log.md).

## Final submission
See [launch and submission instructions](docs/submission/SUBMIT.md), [final report](docs/submission/REPORT.md), [traceability](docs/submission/TRACEABILITY.md), and [Step 7E acceptance](docs/STEP7E.md).
