# M10 scoring service

Step 5 local mode uses native Windows Ollama with the exact
`qwen2.5:3b-instruct-q8_0` artifact. The small Docker scorer adapter calls
`http://host.docker.internal:11434` over the private Docker-to-host path; no
model weights are copied into Docker. Keep Ollama bound to Windows loopback.
`SCORER_MODE=ollama` and `MODEL_LOAD=true` select this mode. The adapter verifies
GGUF architecture, exact parameter count, precision, complete registry digest
and size against `config/model-qwen-base.json`. A real JSON warm-up must pass
before `/ready` returns 200 with `scorer-model.v1` provenance. It allows one active inference and at most
eleven waiting requests for two admitted workflows of six scoring dimensions.

`POST /score` returns a strict six-dimension score contract; `POST /generate`
returns the M8 candidate/objection contract. Both use task-specific Ollama JSON schemas
and reject fabricated evidence IDs
and invalid output, with one bounded correction attempt. The model never returns
the verdict; deterministic M11 owns that decision.

`SCORER_MODE=base` supports the pinned 3B BF16 Transformers checkpoint as an
optional baseline on adequately provisioned hardware. `SCORER_MODE=mock` remains
an explicit Step 2 integration fixture. See [Step 5 setup](../../docs/STEP5.md)
and [laptop commands](../../docs/SETUP_GUIDE.md).
