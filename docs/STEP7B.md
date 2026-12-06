# Step 7B — Kubernetes deployment

Nisar owns this deployment stage; Mussa reviews it. The accepted Step 7A `main` base is `ba3959b`. This stage deploys the full 12-service application and 3 stateful storage services into the `idea-validator` namespace on the local Calico-enabled Minikube cluster (`idea-validator`, Kubernetes `v1.37.0`) within a 16 GB Windows laptop / 3 GiB Docker Desktop WSL2 memory budget.

## Manifests and architecture

- [namespace.yaml](../k8s/namespace.yaml) and [default-deny.yaml](../k8s/network-policies/default-deny.yaml) establish the `idea-validator` namespace and default-deny Ingress/Egress policy.
- [render.py](../k8s/step7b/render.py) generates 60 Kubernetes objects into [manifests.yaml](../k8s/step7b/manifests.yaml):
  - **12 Deployments & ClusterIP Services**: `web-ui` (port 8080, `readOnlyRootFilesystem: true`, proxies `/api` to `http://gateway:8000`), `gateway`, `profile`, `knowledge-live`, `niche-analyst`, `orchestrator`, `ideation`, `validation-agents`, `verdict-engine`, `scorer`, `critic`, and `tool-live`, each with non-root security contexts (`runAsUser: 10001`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `RuntimeDefault` seccomp), `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`), `/health` liveness probes, `/ready` readiness probes, and laptop-bounded CPU/memory requests and limits.
  - **3 StatefulSets & PVCs**: `postgres` (`2Gi` PVC, `PGDATA=/var/lib/postgresql/data/pgdata`, UID/GID/fsGroup `70`, laptop PostgreSQL tuning), `redis` (`512Mi` PVC, `redis:7.4.2-alpine`, `--appendonly yes --maxmemory 48mb --maxmemory-policy noeviction`, UID `999` / GID `1000`), and `qdrant` (`2Gi` PVC, `qdrant/qdrant:v1.13.2`, single-threaded search/optimizer bounds, `/readyz` HTTP probes).
  - **3 ConfigMaps**: `runtime-config` (`SCORER_MODEL_VARIANT=base`, `OLLAMA_MODEL_TAG=qwen2.5:3b-instruct-q8_0`, `HOSTED_FALLBACK_ENABLED=false`, M12 budgets), `verdict-config` (mounted read-only into `verdict-engine` from `config/verdict-v1.json`, preserving M11 verdict rules), and `eval-retrieval-config` (mounts `eval/retrieval/run.py` and `eval/retrieval/cases.json`).
  - **Secrets boundary**: Pods consume only `POSTGRES_PASSWORD` and `WORKFLOW_SERVICE_TOKEN` from Kubernetes Secret `app-secrets`; no secret YAML or `.env` is committed, and `Groq_API` is excluded so `HOSTED_FALLBACK_ENABLED=false` and zero hosted/Groq requests are enforced.
  - **4 Jobs & 1 CronJob**: `profile-migrate`, `knowledge-migrate`, `niche-migrate` (Alembic `upgrade head`), `retrieval-eval` (runs `eval/retrieval/run.py` in-cluster), and `ingest-freshness` CronJob (`0 3 * * *`, `suspend: true`, `concurrencyPolicy: Forbid`).
  - **Autoscaler & Ingress**: `HorizontalPodAutoscaler/gateway` (`autoscaling/v2`, `1–3` replicas, `75%` CPU target) and `Ingress/idea-validator` (`nginx`, `/` -> `web-ui:8080`).
  - **Per-workload NetworkPolicies**: Explicit DNS (`kube-system` UDP/TCP 53), least-privilege service-to-service rules (`web-ui` reaches `gateway:8000` only), `scorer` egress to `OLLAMA_HOST_IP/32:11434`, and `tool-live` (M5) as the only pod permitted public HTTPS (`0.0.0.0/0` TCP 443 excluding RFC1918/loopback/link-local CIDRs).

## Deployment commands (Windows laptop)

`manifests.yaml` intentionally keeps `OLLAMA_HOST_IP=192.0.2.1` (fail-closed documentation IP) in Git. Before applying on Minikube:

1. Stop any running Docker Compose stack (retaining volumes) so the 3 GiB Docker Desktop VM has headroom for Minikube, then start the `idea-validator` cluster with `metrics-server` enabled and load the locally built images (`idea-validator-*:foundation`, `redis:7.4.2-alpine`, `qdrant/qdrant:v1.13.2`).
2. Create `app-secrets` imperatively in `idea-validator` with only `POSTGRES_PASSWORD` and `WORKFLOW_SERVICE_TOKEN` from local `.env`.
3. Render with the cluster-reachable Windows host IPv4 (`host.minikube.internal`, observed as `192.168.65.254`) and apply:

```powershell
$env:OLLAMA_HOST_IP = '192.168.65.254'
.\.venv\Scripts\python.exe k8s/step7b/render.py
kubectl --context idea-validator apply -f k8s/namespace.yaml
kubectl --context idea-validator apply -f k8s/network-policies/default-deny.yaml
kubectl --context idea-validator apply -f k8s/step7b/manifests.yaml
Remove-Item Env:OLLAMA_HOST_IP -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe k8s/step7b/render.py
```

4. Access the UI via `kubectl --context idea-validator -n idea-validator port-forward svc/web-ui 8080:8080` and open `http://127.0.0.1:8080/`. (Minikube's `ingress` controller addon remains disabled by default to preserve laptop RAM; enable it with `minikube addons enable ingress -p idea-validator` if testing the `Ingress` controller directly.)

## Verification observed on `idea-validator` cluster

- **Workloads & storage**: All 15 workload pods (`12` Deployments + `3` StatefulSets) reached `1/1 Running`; all 3 PVCs (`data-postgres-0`, `data-qdrant-0`, `data-redis-0`) bound (`standard`); all 4 Jobs (`profile-migrate`, `knowledge-migrate`, `niche-migrate`, `retrieval-eval`) completed `1/1`. `retrieval-eval` reported `recall_at_5: 1.0` and `mrr_at_5: 1.0` across keyword/vector/hybrid on the 20-query synthetic regression set.
- **Laptop resource measurements (`kubectl top`)**: Node usage `698m` CPU (17%), `2004Mi` memory (68% of `2980408Ki`). Individual pod memory ranged from `5–26Mi` (stateful) and `33–74Mi` (app services).
- **HPA & M11/Ollama connectivity**: `HorizontalPodAutoscaler/gateway` reported live CPU utilization (`16%/75%`). `scorer /ready` and `orchestrator /ready` both returned HTTP `200` with `qwen2.5:3b-instruct-q8_0`, `loaded: true`, `fine_tuned: false`, `hosted_fallback_enabled: false`, `contract: scorer-model.v1`. `verdict-engine /ready` returned `{"status":"ready","service":"verdict-engine","version":"m11@v1"}`.
- **Frontend-to-gateway routing**: In-pod checks and host `kubectl port-forward svc/web-ui 18080:8080` both returned HTTP `200` for `/health`, `/ready`, `/`, `/app/activity`, `/api/health`, and `/api/ready`.
- **Calico NetworkPolicy enforcement (7/7)**:
  - `web-ui` -> `gateway:8000/health`: **ALLOWED** (`200`)
  - `web-ui` -> `scorer:8000/health`: **BLOCKED** (`TimeoutError`)
  - `web-ui` -> `postgres:5432`: **BLOCKED** (`timeout`)
  - `web-ui` -> `192.168.65.254:11434`: **BLOCKED** (`TimeoutError`)
  - `verdict-engine` (non-M5) -> external HTTPS (`hacker-news.firebaseio.com`): **BLOCKED** (`Network is unreachable`)
  - `tool-live` (M5) -> external HTTPS (`hacker-news.firebaseio.com`): **ALLOWED** (`200`, 164 bytes)
  - `tool-live` (M5) -> `postgres:5432`: **BLOCKED** (`TimeoutError`)
- **Rolling update & rollback**: `kubectl set env deploy/gateway STEP7B_ROLLOUT_VERIFY=v2` rolled out cleanly (`maxUnavailable: 0`), and `kubectl rollout undo deploy/gateway` rolled back cleanly to Revision 1 (`1/1 Running`).

## Remaining blockers and next stage

- **Mussa review & merge**: Counterpart review of this Step 7B PR is required before merging into `main`.
- **Cluster-mode caveats**: Minikube's `ingress` addon was left disabled to stay within the 3 GiB Docker VM budget (`port-forward` verified routing instead), and `ingest-freshness` CronJob remains `suspend: true` to avoid unscheduled downloads on the laptop.
- **Next stage**: Step 7C (Jenkins CI/CD pipeline), Step 7D (Mussa frontend deployment validation on Kubernetes), and Step 7E (joint acceptance).
