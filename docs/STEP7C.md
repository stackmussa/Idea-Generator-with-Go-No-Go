# Step 7C — Jenkins CI/CD and deployment

Nisar owns this deployment stage; Mussa reviews it. The accepted Step 7B `main` base is `eab3fad` (PR #50). Step 7C extends the existing [Jenkinsfile](../Jenkinsfile) and [check_images.sh](../scripts/check_images.sh) into an end-to-end delivery pipeline running inside the local `jenkins` container against the `idea-validator` Minikube cluster.

## Infrastructure and pipeline configuration

- **[infra/jenkins/Dockerfile](../infra/jenkins/Dockerfile)**: Extends pinned `jenkins/jenkins:lts-jdk21@sha256:161ec15b027ea80911256552191034bf2aaede1aa39dd06ca1fef60d9b585be5` with `docker-cli`, `docker-buildx`, `docker-compose`, `python3`, `python3-venv`, `python3-yaml`, SHA-256-verified `kubectl v1.37.3`, and `trivy 0.76.2` (from pinned `aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb`). The running `jenkins` container preserves `jenkins_home` (admin user `mussie`), mounts `/var/run/docker.sock` with `--group-add 0`, joins the `idea-validator` Docker network to reach `https://192.168.49.2:8443`, and is memory-capped at `640m`.
- **Credentials**: Cluster access uses a Jenkins `Secret file` credential (`idea-validator-kubeconfig`) uploaded via the Jenkins UI with flattened Minikube certs pointing to `https://192.168.49.2:8443`. No kubeconfig, `.env`, or secret is committed to Git.
- **GitHub & triggers**: Pipeline `idea-validator-delivery` connects to `https://github.com/stackmussa/Idea-Generator-with-Go-No-Go.git` (`*/malik-nisarahmad/7c-jenkins-cicd` for pre-merge testing; switch to `*/main` after merge) with `pollSCM('H/2 * * * *')`, `cron('0 2 * * *')`, `disableConcurrentBuilds()`, and a 45-minute timeout.
- **Pipeline stages ([Jenkinsfile](../Jenkinsfile))**:
  1. `Checkout` (records `GIT_COMMIT` and 7-char `TAG`)
  2. `Image security` ([check_images.sh](../scripts/check_images.sh) — runs Trivy locally inside Jenkins when `trivy` is on `PATH`, avoiding broken Docker-out-of-Docker bind mounts, and skips redundant `redis`/`qdrant` pulls when already cached)
  3. `Foundation validation` (`docker compose config --quiet`, `.venv-ci`, `scripts/check_foundation.py`, `ruff check k8s/step7b/render.py scripts/check_foundation.py`)
  4. `Build and tag SHA image` ([jenkins_deploy.sh](../scripts/jenkins_deploy.sh) `build` — BuildKit build of `TARGET_SERVICE` tagged with `${TAG}`, reusing an existing identical SHA image if present; [.dockerignore](../.dockerignore) excludes `.venv-ci` and `.pytest_cache`; [services/web_ui/Dockerfile](../services/web_ui/Dockerfile) uses BuildKit cache mounts, IPv4-first DNS, and `--network-concurrency=4` while retaining `--frozen-lockfile` and supply-chain verification)
  5. `Scan SHA image` (`jenkins_deploy.sh scan` — Trivy CRITICAL vulnerability gate + repository secret scan)
  6. `Deploy to Minikube` (`jenkins_deploy.sh deploy` — imports SHA image into `idea-validator` containerd, applies `k8s/step7b/`, updates `deploy/${TARGET_SERVICE}`, verifies `kubectl rollout status`)
  7. `Smoke test` ([jenkins_smoke.sh](../scripts/jenkins_smoke.sh) — checks all 12 deployments, `web-ui` `/health` `/ready` `/` `/api/health` `/api/ready`, Ollama `qwen2.5:3b-instruct-q8_0` readiness on `scorer`/`orchestrator`, `verdict-engine` `m11@v1`, and Calico NetworkPolicy blocking `web-ui -> scorer`)
  8. `Nightly evaluation` ([jenkins_eval.sh](../scripts/jenkins_eval.sh) — runs on `TimerTrigger` or `RUN_EVAL=true`; refreshes `retrieval-eval` Job and gates `hybrid` `recall_at_5 >= 0.7` and `mrr_at_5 >= 0.7`)
  9. `post { failure }` automated rollback (`jenkins_deploy.sh rollback` -> `kubectl rollout undo` + `jenkins_smoke.sh` recovery check).

## Observed Jenkins pipeline results

| Build | Commit | Trigger & parameters | Result & duration | Observed outcome |
|---|---|---|---|---|
| **#1** | `766bcfa` | Manual (`TARGET_SERVICE=web-ui`) | `ABORTED` (`1267.7s`) | Timed out at 15m during `web-ui` `pnpm install` (legacy builder missed BuildKit cache, `.venv-ci` inflated context to `86.43 MB`, npm NAT `ECONNRESET`/stalls). Fixed in `e9b8d75` + `docker-buildx`. |
| **#2** | `e9b8d75` | SCM poll change (`web-ui`) | `SUCCESS` (`1144.2s`) | Built & scanned `idea-validator-web-ui:e9b8d75` (0 CRITICAL, 0 secret leaks), imported to Minikube, rolled `deploy/web-ui` to Revision 2 (`:e9b8d75`), passed all smoke checks. |
| **#3** | `e9b8d75` | Manual (`RUN_EVAL=true`) | `SUCCESS` (`550.2s`) | Reused `idea-validator-web-ui:e9b8d75`, passed scan/deploy/smoke checks, and ran `Nightly evaluation`: `retrieval-eval` Job passed (`recall_at_5: 1.0`, `mrr_at_5: 1.0` on `synthetic-regression-v1`). |
| **#4** | `e9b8d75` | Manual (`SIMULATE_ROLLBACK_TEST=true`) | `FAILURE` (`506.4s`, intentional) | Rolled out `:e9b8d75` (Revision 6), passed real checks, intentionally failed smoke check, and executed `post { failure }` rollback (`Revision 6 -> Revision 7`) restoring `idea-validator-web-ui:foundation` with all post-rollback smoke checks passing (`/health=200 /ready=200 /=200 /api/health=200 /api/ready=200`, Ollama `qwen2.5:3b-instruct-q8_0`, `m11@v1`, Calico `web-ui -> scorer` blocked). |

## Observed caveats, warnings, and post-build refinement

- **Pre-build image nuance on Build #4 rollback**: Before Build #4, `deploy/web-ui` ran `:e9b8d75` (Build #3, Revision 4). During Build #4, `kubectl apply -f k8s/step7b/manifests.yaml` temporarily reset `deploy/web-ui` to `:foundation` (Revision 5) immediately before `kubectl set image` set it to `:e9b8d75` (Revision 6). Consequently, `kubectl rollout undo` rolled Revision 6 back to Revision 7 (`:foundation`) rather than Build #3's `:e9b8d75`. After Build #4, `scripts/jenkins_deploy.sh` was updated to read the live `PRE_IMAGE` of `deploy/${TARGET_SERVICE}` and preserve it during `kubectl apply` so future rollbacks restore the exact pre-build revision; this post-build script refinement was syntax-checked locally (`sh -n`) without repeating the full Jenkins run.
- **`kubectl` annotation warning during rollback**: Build #4 logged:
  `Warning: resource deployments/web-ui was previously managed with 'kubectl apply'. Rolling back will not update the kubectl.kubernetes.io/last-applied-configuration annotation, which may cause unexpected behavior on future 'kubectl apply' operations. Consider using 'kubectl apply' with your previous configuration file instead.`
- **Cluster pod restarts**: During the Jenkins build/scan load window on the 3 GiB Docker VM, `knowledge-live` logged `10` restarts (`Exit Code: 137` / liveness `/health` timeouts) and `qdrant-0` logged `3` restarts (`Exit Code: 143` / `NodeNotReady` + liveness `/readyz` timeouts), alongside earlier Step 7B startup restarts (`niche-analyst: 1`, `profile: 1`, `niche-migrate: 1`). All 15 workload pods returned to `1/1 Running` and passed all post-rollback smoke checks.
- **Scope boundaries**: No Groq requests, no retraining, no model downloads, and no Step 7D frontend deployment acceptance work were performed.

## Next steps

1. Mussa reviews and merges the Step 7C PR into `main`.
2. Switch the `idea-validator-delivery` Jenkins job Branch Specifier from `*/malik-nisarahmad/7c-jenkins-cicd` to `*/main` after merge.
3. Proceed to Step 7D (Mussa frontend deployment validation on Kubernetes).
