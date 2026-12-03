# Setup guide

Current laptop: see the Step 5 Qwen 3B instructions below. The original 8 GB
resource profile is preserved as the historical baseline.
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

## 8 GB laptop: bounded Docker/WSL profile

At the user's request, `C:\Users\User\.wslconfig` was created with:

```ini
[wsl2]
memory=1536MB
processors=4
swap=1GB

[experimental]
autoMemoryReclaim=dropCache
```

This is a machine setting, outside Git, and applies to **all WSL 2 distributions**,
including Ubuntu and Docker Desktop. The prior 2 GB setting was backed up at
`C:\Users\User\.wslconfig.bak-20261202-step5`; the other settings were retained.
After a graceful stop and restart, Docker reports 1,469,632,512 bytes of Linux
usable memory and four CPUs; VM overhead makes this lower than 1536 MiB.
The 1 GiB swap file is disk-backed headroom, not additional physical RAM. Windows
Docker Desktop processes are separate from this VM cap. Automatic cache reclaim
returns unused Linux page-cache memory to Windows after builds.
See [Microsoft's settings reference](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
and [Docker's WSL guidance](https://docs.docker.com/desktop/features/wsl/).

Apply `docker-compose.laptop.yml` **last**. It limits each app/data container and
tunes Postgres buffers/connections, Redis memory (no eviction of live sessions),
Qdrant worker counts and CPU use. Existing volumes and records are preserved.
For the basic accounts/evidence application:

```powershell
docker compose --parallel 1 -f docker-compose.yml -f docker-compose.evidence.yml -f docker-compose.laptop.yml --profile app --profile evidence up -d --wait gateway niche-analyst
```

## Step 5 Qwen 3B local inference

Use the existing native Windows Ollama installation. Pull the artifact pinned in
`config/model-qwen-base.json` and benchmark it with Docker stopped first:

```powershell
ollama pull qwen2.5:3b-instruct-q8_0
ollama show qwen2.5:3b-instruct-q8_0
.\.venv-model\Scripts\python.exe scripts/benchmark_ollama.py
```

Keep Ollama bound to the Windows loopback address; Docker Desktop can reach it at
`host.docker.internal:11434`. Set `STEP5_SCORER_URL=http://scorer:8000`,
`STEP5_MODEL_PROVIDER=ollama`, and the private `WORKFLOW_SERVICE_TOKEN` in ignored
`.env`. Omit `OLLAMA_MODEL_TAG` to select the manifest default, or set it to the
exact approved tag. For the upgraded host, start from a 3072 MB WSL2 cap once
Windows has sufficient free RAM, preserving the other WSL settings. The cap
applies to all WSL2 distributions. Measure actual headroom before inference.
Then start the stack:

```powershell
docker compose --parallel 1 -f docker-compose.yml -f docker-compose.evidence.yml -f docker-compose.step5.yml -f docker-compose.laptop.yml --profile app --profile evidence --profile step5 build profile gateway orchestrator ideation validation-agents verdict-engine scorer
docker compose --parallel 1 -f docker-compose.yml -f docker-compose.evidence.yml -f docker-compose.step5.yml -f docker-compose.laptop.yml --profile app --profile evidence --profile step5 up -d --wait gateway orchestrator ideation validation-agents verdict-engine scorer
```

For live browser acceptance, save at least two relevant corpus-backed ideas in
an ignored JSON file as an array with `title`, `text`, `revisedText` and `niche`
on each object. In `services/web_ui`, set `UI_EVIDENCE_CASES` to the absolute
file path and run:

```powershell
$env:UI_LIVE_QWEN = '1'
pnpm test:e2e -g 'live Qwen'
```

For an isolated worktree, also set `UI_ENV_FILE` and `UI_TEST_PYTHON` to the
original local environment file and Python executable. The test reports stages,
scores, evidence IDs and timings under ignored `output/step5/qwen3b-browser/`.
Review citation support against the actual excerpts before signing off.

Build sequentially (`--parallel 1`). Do not start the ingestion job, Step 2 mock
services or Minikube alongside this stack. The earlier Minikube 3072 MB command
exceeds this 1536 MB VM cap; revisit the resource budget for that later phase.
The React development server runs on Windows using its README instructions.
M10 checks the exact Q8 tag/digest and warms it with real JSON inference before
reporting ready. Ollama holds weights on Windows, outside the Docker VM.

Stop the local profile without deleting named volumes:

```powershell
docker compose -f docker-compose.yml -f docker-compose.evidence.yml -f docker-compose.step5.yml -f docker-compose.laptop.yml --profile app --profile evidence --profile step5 stop
ollama stop qwen2.5:3b-instruct-q8_0
docker desktop stop
```

The 2026-12-02 real Q8 test exposed severe Windows paging at under 200 MiB free
RAM despite all twelve required containers fitting their individual limits.
Docker's API returned 500 and the WSL VM had to be stopped. The 1536 MB cap
remains configured, but full Step 5 reliability is **not verified** on this
machine. See [measured acceptance record](STEP5.md#current-q8_0-local-mode-and-acceptance)
before repeating a full model-backed run.

Previously verified under 2 GB: all eleven app/data containers healthy; the real browser
registration/profile/draft/version/comparison/niche/evidence/logout journey
passed. Combined container usage after that journey was about 0.82 GiB; limits
are caps, not fixed reservations. No OOM restart was observed. This is a measured
student-development workload, not a guarantee for larger datasets/concurrency.
Use `docker stats --no-stream` and `docker inspect` to check usage/OOM state.

Historical initial-setup note (superseded): Python 3.12, .venv, GitHub CLI, Docker integration and Minikube were prepared during the first audit. Current runtime status and startup commands are in the laptop resource profile above and STEP5.md. Do not reinstall these tools or use the earlier 3072 MB Minikube command with the active 1536 MB WSL cap.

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
