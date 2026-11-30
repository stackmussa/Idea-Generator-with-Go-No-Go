# M5 Tool Layer foundation
Nisar, Step 2 / IG-05. POST /fetch accepts shared.tool_contracts.FetchRequest,
returns untrusted text, source URL, timestamp and explicit mock flag. /health
and /ready are process/config readiness, not a claim every external site is up.

TOOL_MODE=mock by default: returns synthetic text and makes no network request.
TOOL_MODE=live enables bounded HTTPS GET, with exact TOOL_ALLOWED_DOMAINS (comma
separated lowercase hostnames, no wildcard). TOOL_TIMEOUT_SECONDS defaults 3,
TOOL_REQUESTS_PER_MINUTE defaults 10 per domain/process. Connections pin a
validated public DNS address while preserving TLS verification/SNI and Host.
No credentials, IP literals, private/mixed DNS, redirects or environment proxies.
Responses are limited to 64 KiB; errors omit URL contents and connection details.

This is not full source collection or a sanitizer/robots/terms pipeline. Live
fetch is an internal foundation API, not permission to collect a source. A source
policy review and Step 3 protections must precede collectors. Final Kubernetes
M5-only egress and distributed limiting remain later work. Mock integration uses
only example.com and is never represented as real market evidence.

Run: python -m uvicorn services.tool_layer.app:app --port 8005.
Test: python -m pytest tests/test_tool_layer.py -q. Docker build from repo root:
docker build -f services/tool_layer/Dockerfile -t tool-layer:dev .
