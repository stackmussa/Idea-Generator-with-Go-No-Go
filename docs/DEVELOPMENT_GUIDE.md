# Development workflow
Create one issue per task, one short branch `codex/<issue>-<purpose>`, conventional commits, PR linked with Closes #N. Both members author code and review the other's work; no module ownership assigned. Before first commit inspect `git diff --cached`, `git status` and ignored secrets. No automated push.

After user approval, configure GitHub Settings > Rules > main: require PR, one approval by other member, dismiss stale approvals, require CI, disallow force pushes/deletion and direct pushes. Require the foundation check initially; add mandatory lint/type, verdict unit, UI component, retrieval gate, Docker scan/build and manifest checks as implemented. Do not claim future gates pass. Preserve a deliberately resolved merge-conflict PR screenshot later.

Python: `.\.venv\Scripts\python.exe -m pytest` once meaningful tests exist. `ruff check .`, `mypy services` after service code exists. Current foundation CI validates Compose and structured config. No empty tests are created.

Run infra: `docker compose up -d --wait`; inspect `docker compose ps`, `docker compose logs --tail 50`; stop via `docker compose stop`. There is no running application endpoint yet. Each service will have its own multistage Dockerfile, non-root user, exact dependency lock, /health, /ready and requests/limits measured under load. SHA image tags and Trivy critical vulnerability gate are required before release. Current infrastructure version tags are reproducibility starters and require vulnerability scanning/updating before shared deployment.

Jenkins currently validates foundation only. Later: merge checkout -> build SHA images -> scan -> push -> deploy test cluster -> smoke -> promote; nightly evaluation compared with baseline must stop promotion on failure. Use Linux agent, least-privilege registry/kubeconfig credentials in Jenkins, never Git. Poll SCM if laptop cannot receive webhook. Demonstrate rollout and `kubectl rollout undo`, green/failing Actions and Jenkins runs.

Initial: Git, Python 3.12, Docker/Compose, Postgres/Redis/vector infrastructure. Later: FastAPI/Pydantic, React/TypeScript/Node/npm, Transformers/PEFT/TRL, Jenkins/Trivy, cluster and evaluation/observability. Optional: Helm, DBeaver, Redis Insight, Postman; Prometheus/Grafana recommended later, a /metrics dashboard is allowed instead. Avoid global installs and laptop model training.

## Approved bootstrap and current commands
The owner approved one initial main push for the empty repository; subsequent changes require branches/PRs and the other member's review. Require foundation, image-security and secret-scan checks. Protection payload is in config/main-protection.json. CI builds SHA-tagged Postgres image and scans all infrastructure; local tag foundation is development only. RAG, fine-tuning, deployment and other application quality gates remain implementation milestones.

Use Ubuntu environment: `source ~/.venvs/scd-project/bin/activate` from /mnt/c/SCD_Project. All project dependency installation remains isolated. See SECURITY_SCAN.md before any shared deployment; remaining HIGH findings are recorded.
