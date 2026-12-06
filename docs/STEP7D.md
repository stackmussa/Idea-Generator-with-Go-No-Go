# Step 7D — Frontend deployment verification

Mussa (`stackmussa`) owns this stage on branch `stackmussa/7d-frontend-deployment` (branched from merged `main` commit `4e1f1c3`, PR #51); Nisar (`malik-nisarahmad`) reviews it manually before merge.

## Cluster and routing state verified

- **Deployed `web-ui` pod**: `web-ui-785996f9b7-kghzp` (`1/1 Running`, `10.244.12.48`) running `idea-validator-web-ui:3b9f8c7` with `GATEWAY_URL=http://gateway:8000` inside namespace `idea-validator`.
- **Same-origin proxy & SPA serving** (via `kubectl port-forward svc/web-ui 18080:8080`):
  - `GET /health` -> `200` (`text/plain`, `ok`)
  - `GET /ready` -> `200` (verifies `dist/index.html` and cluster-internal `http://gateway:8000/health` across Calico `NetworkPolicy`)
  - `GET /config.js` -> `200` (`window.__IDEA_CONFIG__ = { apiBase: "/api" };`)
  - `GET /` and `GET /app/activity` -> `200` (`text/html`, `Cache-Control: no-store`, loads `/theme-init.js` and `/config.js`)
  - `GET /api/health` -> `200` (`{"status":"ok","service":"gateway"}`, `Cache-Control: no-store`)
  - `GET /api/ready` -> `200` (`{"status":"ready","service":"gateway"}`, `Cache-Control: no-store`)
- **Unknown-route recovery**: Direct navigation to `/does-not-exist-step7d` in Chromium renders the styled `404 · A different direction` (`This page isn’t on the map.`) screen with recovery links (`Open workspace`, `Product overview`).
- **Gateway runtime env (`deploy/gateway`)**: `WORKFLOW_MODE=step5`, `STEP5_MODEL_PROVIDER=ollama`, `STEP5_MODEL_VARIANT=base`, `GATEWAY_REQUESTS_PER_MINUTE=120`, wired internally to `profile`, `orchestrator`, `knowledge-live`, and `niche-analyst`.

## Authentication, session persistence, cookies, and logout

- **Cookie and browser-storage posture**:
  - `document.cookie` remained `""` across `/auth/register`, `/auth/login`, `/onboarding`, `/app/settings`, `/app/validate`, `/app/niches`, hard reload, and logout.
  - `POST /api/auth/login` returned `200` with `token_type: "bearer"`, `expires_in: 3600`, `X-Request-ID`, and **no `Set-Cookie` header** (`credentials: "omit"` enforced in [api.ts](../services/web_ui/src/services/api.ts)).
  - `sessionStorage` remained empty (`length === 0`); `localStorage` stored only UI appearance keys (`idea-studio.*`) and zero tokens, emails, or credentials.
- **Session persistence & revocation**:
  - Within the SPA session, Bearer auth persisted across client-side routes (`/onboarding` -> `/app` -> `/app/settings` -> `/app/validate` -> `/app/niches` -> `/app`).
  - Browser hard reload (`page.reload()`) cleared React in-memory auth state and redirected `/app` to `/auth/login` cleanly without leaking any session token or cookie.
  - Live Redis verification (`redis-0`) confirmed active opaque session hash `ig:session:<sha256>` (`EXISTS=1`, `TTL=3600` after login), and `POST /api/auth/logout` returned `204`, deleted the Redis session (`EXISTS=0`), and caused subsequent `GET /api/profile` with the revoked token to return `401` (`WWW-Authenticate: Bearer`).
  - Unauthenticated `GET /api/workflows/ready` and invalid-token `GET /api/profile` both returned `401` with `WWW-Authenticate: Bearer`. Calling `GET /api/workflows/ready` before saving a student profile returned `404` (`Resource not found`), then returned `200` once `PUT /api/profile` persisted profile v1.
- Disposable verification accounts (`step7d-probe-*`, `ui-e2e-*`) were deleted from `postgres-0`, restoring `users` count to `0`.

## M11 verdict engine and frontend API connectivity

- **Cluster `verdict-engine` (`deploy/verdict-engine`)**: `VERDICT_CONFIG_PATH=/app/config/verdict-v1.json`, `/health` and `/ready` returned `{"status":"ready","service":"verdict-engine","version":"m11@v1"}`, matching [verdict-v1.json](../config/verdict-v1.json) (`version: v1-starting-presets-untuned`, `T_go: 70`, `T_no: 50`, `floor: 1.5`, `confidence_floor: 0.5`, `sensitivity_dimension: least_confident`, weights for `startup` `[25,20,20,15,15,5]`, `portfolio` `[15,15,15,25,10,20]`, `course_project` `[10,10,15,35,10,20]`).
- **Gateway `/api/workflows/ready`**: Returned `200` with `mode: "step5"`, `status: "ready"`, and base Ollama model `Qwen/Qwen2.5-3B-Instruct` (`tag: "qwen2.5:3b-instruct-q8_0"`, `quantization: "Q8_0"`, `loaded: true`, `fine_tuned: false`, `hosted_fallback_enabled: false`); displayed live in `/app/validate` without triggering model inference.
- **Drafts, niches, and evidence search via `/api/*`**: `POST /api/ideas`, `POST /api/ideas/{id}/versions` (`latest_version: 2`), `GET /api/ideas`, `POST /api/niches/analyze` (`200`, `total_cards: 0`, `version: "m7-rules-v1.1"`), and `POST /api/evidence/search` (`200`, `items_count: 0`, `method: "bm25_lsa_rrf_rerank_v1"`) all routed cleanly through `web-ui` -> `gateway`.

## Integration change made

- **[services/web_ui/playwright.config.ts](../services/web_ui/playwright.config.ts)**: Added `UI_BASE_URL` environment support (`process.env.UI_BASE_URL || "http://127.0.0.1:5173"`) and skipped spawning Vite's dev `webServer` when `UI_BASE_URL` is supplied, allowing Playwright E2E runs directly against the deployed Kubernetes `web-ui` pod while keeping local Vite defaults unchanged.

## Checks run and visual evidence

1. **Targeted frontend checks** (`services/web_ui`): `pnpm lint`, `pnpm test` (`6` files, `41` tests passed), `pnpm build` (`tsc --noEmit && vite build`, `674ms`), and repo check `scripts/check_foundation.py` (`Validated 7 YAML files and verdict preset invariants`).
2. **Playwright E2E against deployed Kubernetes `web-ui`** (`UI_BASE_URL=http://127.0.0.1:18080`, `UI_LIVE_API=1`, `UI_LIVE_QWEN` unset):
   - Suite run: Tests 1–3 passed (`18` routes × `2` themes × `4` widths + `72` axe scans in `2.7m`, mobile nav/command palette/themes/demo `7.2s`, network error recovery `1.6s`); Test 5 (`live Qwen...`) skipped (reserved for Step 7E). Test 4 initially failed at disposable DB cleanup (`studio.spec.ts:60`) because Kubernetes Postgres requires `port-forward svc/postgres` and `POSTGRES_USER=idea_app`.
   - Test 4 re-run with `port-forward svc/postgres 15432:5432` and Kubernetes Postgres credentials passed (`1 passed (12.8s)`): registration, onboarding/profile, idea drafts & versions, empty-corpus niches (`0 real cards`), evidence search (`0 excerpts for`), and logout.
3. **Browser & HTTP verification scripts** (`verify_step7d_http.py`, `verify_step7d_browser.mjs` against `127.0.0.1:18080`): Verified zero `Set-Cookie`, empty `document.cookie`/`sessionStorage`, Redis session lifecycle, `light`/`dark` Settled Settings UI, `/app/validate` readiness, and strictly same-origin `/api/*` traffic (`26` API calls, `0` external requests).
4. **Screenshots captured & visually inspected** (gitignored under `output/step4/screenshots/` and `output/step7d/screenshots/`): Landing dark/light (`dark-1440-_.png`, `light-1440-_.png`), Verdict dark/light (`dark-1440-_app_verdicts_demo-study.png`, `light-1440-_app_verdicts_demo-study.png`), Mobile niches & profile picker (`dark-360-_app_niches.png`, `profile-picker-mobile.png`), and live cluster captures (`live-register-dark.png`, `live-settings-dark.png`, `live-settings-light.png`, `live-validate-ready-dark.png`, `live-niches-empty-corpus-dark.png`, `live-logged-out-dark.png`, `live-unknown-route.png`). No layout overlap, console/routing crash, or contrast defects observed in settled dark/light states.

## Remaining limitations (honest record)

- **`Ingress` external address empty**: `Ingress/idea-validator` (`nginx`, port `80`) exists in Kubernetes, but Minikube's `ingress` controller addon is not enabled to preserve RAM on the 3 GiB Docker Desktop VM; browser verification accessed `svc/web-ui` via `kubectl port-forward`.
- **Kubernetes knowledge corpus is currently empty (`knowledge.cards = 0`)**: UI empty-state handling (`0 real cards`, `No matching niches`, `0 excerpts`) passed end-to-end; populated corpus rendering and full live Qwen Validate/Discover/What-if/M11 live run execution remain deferred to Step 7E.
- **No Jenkins build, Ollama inference, Groq request, or dataset/model changes** were run during Step 7D.
