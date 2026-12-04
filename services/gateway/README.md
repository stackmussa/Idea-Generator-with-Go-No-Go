# M1 API Gateway

Mussa's Step 2 feature (IG-03). Python 3.12 and the FastAPI/Pydantic choice
already proposed in docs/ARCHITECTURE.md. No Nisar-owned service is implemented.

From the repository root, install requirements.txt and requirements-dev.lock.txt
in the project environment. Run `python -m uvicorn services.gateway.app:app --port 8000`.
Configure PROFILE_SERVICE_URL to the internal profile service origin (default
`http://profile:8000` for container DNS). Do not put credentials in that URL.

`/health` checks the process. `/ready` calls the profile service's `/ready` with
a three-second timeout and returns 503 if unavailable. It never reports ready
merely because the gateway is alive. Errors omit input bodies and upstream
connection details; every response includes a generated X-Request-ID.

Run `python -m pytest tests/test_gateway.py`, `python -m ruff check services tests`,
and `python -m mypy services` from the root. The gateway uses the canonical shared
M1/M2 errors and request IDs instead of maintaining a second error implementation.

Build from the root: `docker build -f services/gateway/Dockerfile -t gateway:dev .`.
The multistage image uses a pinned digest and non-root user. This local dev tag
does not replace commit-SHA tags required for delivery.

## Initial application routes

The gateway now validates and forwards registration/login/logout, GET/PUT
/profile, GET/POST /ideas and GET/POST /ideas/{id}/versions to M2. It forwards
only bearer credentials and the request ID, not client-supplied user assertions.
Success and error responses must match canonical Pydantic models; bad responses
or redirects return safe 502 errors. Network/dependency failures return 503.
X-Cache and authentication challenges are preserved without upstream details.

Bodies are limited to 64 KiB, including chunked input. A bounded in-memory
per-client limit defaults to 120 requests/minute, per process; /health and /ready
are exempt. M2 also enforces account-based authentication limits in Redis.
The container disables proxy-header trust; configure trusted ingress identity
and a distributed edge limiter during multi-replica deployment. No CORS origins
are enabled implicitly. The later UI must use same-origin deployment or an
explicit reviewed origin policy.

Run the application via `docker compose --profile app up -d --build --wait gateway`.
Open http://127.0.0.1:8000/docs for API documentation; no product UI yet. M2 is
internal-only; its migrations run in a one-shot service before startup.
Tests and real dependency/restart verification are in services/profile/README.md.
No Discover/Validate workflow is mocked: those routes wait for Nisar and joint
integration. These feature branches depend on the accepted shared contracts;
main remains unchanged until the normal PR review/merge workflow is completed.

## Evidence search (user-authorized Step 4 revision)

POST `/evidence/search` authenticates the bearer session/profile through M2,
then sends canonical SearchRequest to internal M6 `/search`. Only X-Request-ID
is forwarded to M6; browser credentials and caller-provided upstream URLs are
never forwarded. SearchResponse is validated, bounded by the requested limit,
and failures/redirects return safe dependency errors. Query is 1–500 characters;
source/niche/since filters are optional and limit is 1–20. Excerpts preserve
exact card/chunk IDs, quote, source, URL, retrieval timestamp and synthetic flag.

`KNOWLEDGE_SERVICE_URL` is a server-only service origin. The evidence overlay
sets it to `http://knowledge-live:8000`; the Step 2 default targets the existing
basic knowledge-base service and may return marked synthetic results. No M6
port is exposed. Use the evidence overlay for real-corpus UI verification.
