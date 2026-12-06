# Step 7A — containerization

Nisar owns this deployment stage; Mussa reviews it. The accepted Step 6 `main` base is `7382d12`. Eleven existing backend/service Dockerfiles already build distinct non-root images with health checks. The Step 7A addition builds the frontend as a twelfth application image, serves its static assets as a non-root user, and proxies `/api` to the private `gateway` service. `/health` checks the UI process; `/ready` also checks the built entry page and gateway health. The Compose overlay binds the UI only to loopback on port 8080, uses a read-only filesystem, and enables no-new-privileges. No secret is embedded in the image or sent to the browser.

Use the existing local `.env` with `POSTGRES_PASSWORD` and `WORKFLOW_SERVICE_TOKEN`; never commit it. Keep `SCORER_MODEL_VARIANT=base` and `HOSTED_FALLBACK_ENABLED=false`. The installed base Ollama tag remains on the host. To build only the UI image and attach it to an already running Step 5 stack:

```powershell
$files = @('-f','docker-compose.yml','-f','docker-compose.evidence.yml','-f','docker-compose.step5.yml','-f','docker-compose.step7a.yml')
docker compose -p idea-validator --env-file .env @files --profile app --profile evidence --profile step5 --profile step7a build web-ui
docker compose -p idea-validator --env-file .env @files --profile app --profile evidence --profile step5 --profile step7a up -d --no-deps web-ui
```

For a fresh local stack, use those same Compose files and profiles with `up -d --wait` and explicitly select the services `postgres redis qdrant profile-migrate profile knowledge-migrate knowledge-live niche-migrate niche-analyst tool-live scorer critic ideation validation-agents verdict-engine orchestrator gateway web-ui`. This reuses the existing migration jobs and dependencies without running the ingestion job. It requires the already installed base Ollama model; no weights are included in Docker. Open `http://127.0.0.1:8080/`. This is a local container smoke path, not Kubernetes acceptance.

The combined Compose configuration declares 15 distinct `idea-validator-*` image names, including job variants, exceeding the guide's six-image minimum. The UI image built successfully with locked pnpm dependencies and a production Vite build. After the final pinned-image rebuild, the container reported `healthy`, ran as non-root `app` with a read-only root filesystem, and returned HTTP 200 for `/health`, `/ready`, `/`, `/app/activity` and `/api/health`. Existing backend images were not rebuilt; no model request, hosted inference, ingestion, training, Kubernetes or Jenkins action was performed.

Existing `scripts/check_images.sh` scans every configured image and can pull a vulnerability database; it was inspected but not run for this focused stage. Step 6 academic and hosted evaluation limitations remain in `STEP6_ACCEPTANCE.md` and carry forward to Step 7E.
