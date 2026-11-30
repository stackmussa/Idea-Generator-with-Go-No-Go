# Idea Generator with Go / No-Go
CS4032 Software Construction and Development. Team: Mussa Raza and Nisar Ahmad.

Status: Mussa's Step 2 M1/M2 foundations are implemented and locally verified; AI workflows and the product UI are still planned. Discover will generate profile-fit, evidence-backed ideas; Validate will produce GO, PIVOT, NO-GO or INSUFFICIENT EVIDENCE through deterministic M11. BORDERLINE describes stability.

Planned stack: Python 3.12/FastAPI, React/TypeScript, Postgres, Redis, Qdrant, fine-tuned 1B-3B model, Docker, Kubernetes, GitHub Actions and Jenkins. FastAPI/Pydantic are adopted; other future technology choices remain documented recommendations.

Start with [setup](docs/SETUP_GUIDE.md), [audit](docs/ENVIRONMENT_AUDIT.md), [validation](docs/VALIDATION.md), [architecture](docs/ARCHITECTURE.md), [official requirements](docs/PROJECT_REQUIREMENTS.md), [development workflow](docs/DEVELOPMENT_GUIDE.md), [decisions](docs/decisions), and [AI log](docs/ai-usage-log.md).

Repository: services/ for future deployables; jobs/ for ingestion/training; schemas/ for contracts; config/ for initial verdict presets; eval/ for evaluation plans; k8s/ for initial manifests; docs/ for setup and requirements. Original PDFs are retained.

Prerequisites: Docker Desktop Linux engine, Python 3.12 for service development; Minikube and kubectl for cluster validation. Copy .env.example to .env only if absent and replace the password locally, then `docker compose up -d --build --wait`. PostgreSQL, Redis and Qdrant bind only to localhost and persist in named volumes. There is no application UI to launch yet. `docker compose stop` stops infrastructure.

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
services or joint Discover/Validate workflow; there is no product web UI yet.
