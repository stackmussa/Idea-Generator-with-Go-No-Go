# Setup guide
Use Windows PowerShell in C:\SCD_Project unless stated otherwise. Read ENVIRONMENT_AUDIT.md and VALIDATION.md for observed status.

1. Start Docker Desktop: `docker desktop start`. Success: `docker info` shows a Server section.
2. Docker Desktop Settings > Resources > WSL Integration: enable Ubuntu, Apply & Restart. In Ubuntu run `docker version`; success shows Linux Client and Server. Official guidance: https://docs.docker.com/desktop/features/wsl/ . Do not install a second daemon inside Ubuntu.
3. Install Python 3.12 alongside existing Python: `winget install --id Python.Python.3.12 --exact --source winget --accept-source-agreements --accept-package-agreements`. Open fresh PowerShell, then `py -3.12 -m venv .venv`; `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`. Success: Python 3.12 and successful package installation. Use python -m pip inside this venv; no global pip configuration needed.
4. `Copy-Item .env.example .env` only when .env does not exist; set POSTGRES_PASSWORD to a random local secret. Then `docker compose up -d --wait`. Named volumes keep data. `docker compose down` stops services; never use -v unless deliberately deleting data.
5. `docker compose exec postgres pg_isready -U idea_app -d idea_validator`; expect accepting connections. `docker compose exec redis redis-cli ping`; expect PONG. `Invoke-RestMethod http://localhost:6333/readyz`; expect ready response.
6. Run infrastructure and cluster sequentially on this 8 GB host. Stop Compose with `docker compose stop` before cluster setup. `minikube start -p idea-validator --driver=docker --cni=calico --cpus=2 --memory=3072`. Success: `kubectl --context idea-validator get nodes` shows Ready. Reference: https://minikube.sigs.k8s.io/docs/handbook/network_policy/ . Calico selected because it enforces policies; Cilium is a valid alternative but introduces another setup path.
7. `kubectl --context idea-validator apply -f k8s/namespace.yaml`. Apply network policy only with explicit service allowances ready; default deny alone intentionally blocks workloads. Follow k8s/README.md for enforcement proof.
8. Configure Git identity with your own name/email, then install/authenticate GitHub CLI: `winget install --id GitHub.cli --exact --source winget`; `gh auth login`. Run `gh auth status`; `gh api repos/stackmussa/Idea-Generator-with-Go-No-Go`; verify permissions.push. `gh api repos/stackmussa/Idea-Generator-with-Go-No-Go/collaborators` verifies collaborator state if authorized. Never paste tokens into docs.

No main protection, visibility, permissions, pushes or merges were changed. See DEVELOPMENT_GUIDE.md for the approval-required GitHub settings.

Current machine update: Python 3.12, .venv, GitHub CLI, Docker integration and cluster are now prepared. Do not reinstall. Use the existing .env and .venv. GitHub sign-in is the remaining user step. Infrastructure containers are stopped; `docker compose up -d --wait` restarts them. Cluster is left running. On this memory-limited machine, `minikube stop -p idea-validator` before running the full Compose stack is recommended.

## Ubuntu development environment now verified
In Ubuntu terminal, project directory `/mnt/c/SCD_Project`:
```bash
source ~/.venvs/scd-project/bin/activate
python --version
python -m pip check
python scripts/check_foundation.py
```
Expect Python 3.12.16, no broken requirements and successful config validation. User-local uv 0.13.10 manages this Python; system Python is untouched. Official reference: https://docs.astral.sh/uv/guides/install-python/ . Use `~/.local/bin/uv` explicitly if needed; no shell startup changes were made. Windows `.venv` is separate.

Compose now builds a non-root PostgreSQL wrapper: use `docker compose up -d --build --wait`. Redis/Qdrant pins are immutable digests. Review docs/SECURITY_SCAN.md for remaining HIGH findings.
