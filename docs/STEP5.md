# Step 5 implementation and acceptance record

Updated 2026-12-02. Status: **implementation under local review; real model and
live application acceptance NOT VERIFIED**. This record supersedes the Step 4
capability inventory for Discover, Validate, verdict, what-if and scored history.
The Step 4 dark/light design and explicit synthetic previews remain available.

## What exists

| Workstream | Implementation | Outstanding acceptance |
| --- | --- | --- |
| Mussa / M11 | Pure deterministic engine, ordered hard gates, goal weights, confidence, first-five floors, accepted objections, 14 sensitivity cases and bounded hypothetical projections | Counterpart review; real-model result validation |
| Mussa / M1/M2/UI | Authenticated public facade, immutable evaluation snapshots, additive migration `0002_step5_evaluations`, ownership checks, draft storage, actual run polling, clarification/cancel, history, comparison and re-evaluation; real Postgres/Redis and storage/evidence browser checks passed | Full browser journey with original model |
| Nisar / M3 | Durable state machine in M2; two-run capacity; UUID idempotency; deadline/cancellation; real clarification restart and model-offline failure checks passed; completion/cancel race fixed | Real-model workflow recovery and end-to-end results |
| Nisar / M8 | Ideator → Gap Analyst → Skeptic; at most three rounds per candidate; exact evidence pain excerpt; reject unsupported objections; discard extractive safety failures | Generation quality and context fit on the actual checkpoint |
| Nisar / M9 | Four logical concurrent agents, six dimensions, computed features, bounded source-diverse quotations, validated score and gate provenance | Rubric calibration and quality with actual inference |
| Nisar / M10 | Lazy original-checkpoint loader, native BF16 checks, strict JSON, one invalid-output retry, queue/backpressure/deadline/cancellation, truthful readiness; CPU packages installed and small-operation probe passed | Full model loading, memory/latency measurements and real scoring |
| Shared | Canonical Pydantic and browser response contracts, controlled-provider integration tests, optional CPU/CUDA dependency locks, Compose overlay and benchmark | Mussa/Nisar human reviews; published CI; live E2E |

One Codex session implemented both workstreams at Mussa's request. The current
Git identity is Mussa's authenticated identity; Nisar authorship/review is not
claimed. The user authorized publication of all current work. The four Step 4
commits are published in [PR #24](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/pull/24).
The reviewed fixes and Step 5 work are committed in separate groups on
`codex/23-step5-workflows`, based on that Step 4 branch. The dependent PR, current
CI and remaining acceptance are tracked by [issue #23](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/issues/23).
Merge Step 4 first, then retarget the dependent PR to main. Actual counterpart
approval remains required; no approval or protected merge is fabricated. Existing
unrelated audit edits were preserved. User master/workflow/prompt Markdown is
ignored; production configuration, rubrics and handoff documentation are tracked.

## Hardware blocker and model identity

Required model: **Qwen/Qwen2.5-1.5B-Instruct**, pinned revision
`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, 1,543,714,304 BF16 parameters.
Native BF16 weights alone occupy 3,087,428,608 bytes, approximately 2.88 GiB.
The selected implementation rejects quantized modules/configuration, different
model/revision/dtype, automatic device choice and multiple inference workers.
It verifies every parameter's dtype and the loaded checkpoint revision.
Tokenizer and original chat template load from the same pinned revision.

This laptop has about 7.49 GiB usable RAM, an Intel Core Ultra 7 255H and Intel
integrated graphics; no NVIDIA accelerator was found. After the user closed
unused apps, Windows reported 2,603,928 KiB free (about 2.48 GiB). WSL had no
running distributions and Docker/project services were already stopped. No user
applications were terminated. Free disk was approximately 378 GiB.

The model-only loader requires 5 GiB free physical RAM on CPU. This is a
conservative implementation guard, not a measured minimum or a guarantee that
the full stack fits. CPU BF16 operations have not yet been probed because the
RAM guard rejects loading first. The benchmark preflight recorded NOT_VERIFIED
and downloaded no weights. A GPU target must pass a real native-BF16 capability
check and have at least 4 GiB free VRAM. No FP32/FP16 or quantized fallback exists.

The user subsequently authorized the model download (2026-12-02): **DOWNLOAD
VERIFIED**. All ten original files are cached under
`models/weights/huggingface/models--Qwen--Qwen2.5-1.5B-Instruct/snapshots/989aa7980e4cf806f80c7fef2b1adb7bc71aa306/`
(3,098,973,447 bytes total). Tokenizer, configuration, license and model-card
files passed upstream Git blob hash checks. The 3,087,467,144-byte weight file
matches upstream SHA-256
`dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`.
Reading its safetensors header verified all stored tensors are BF16 and contain
1,543,714,304 parameters. Configuration has no quantization settings; the original
tokenizer chat template is present. No weight conversion or loading occurred.
The interrupted transfer resumed after the user restored the connection; all
temporary range files were removed after successful verification. Model files,
the local download helper and verification report remain Git-ignored. Report:
`output/step5/model-download-report.json`. Torch/Transformers and their pinned
dependencies are now installed in ignored `.venv-model`; `uv pip check` passed.
A real 16×16 CPU BF16 matrix operation passed with Torch 2.14.1+cpu; the CPU
reports AVX2 and no CUDA device is available. This is an operation compatibility
probe, not full Qwen inference or a claim of native BF16 CPU instructions.
Full model execution and live AI E2E remain **NOT VERIFIED**: after the capped
application stack started, the benchmark declined at about 0.94 GiB free RAM,
below the unchanged 5 GiB model-only CPU guard. No guard/dtype was weakened.
Optional locks are resolved and the CPU runtime imports successfully, but are
not yet validated by full-model inference.
Selected package versions: Torch 2.14.1, Transformers 5.25.0, Accelerate 1.16.0,
Safetensors 0.8.0 and psutil 7.2.2. CPU and Linux CUDA 12.6 locks are separate;
CUDA installation is intentionally opt-in. Compatibility of the complete runtime
remains subject to the actual model benchmark.

The user's subsequent Docker resource request is applied and verified: a 2 GB
WSL VM cap, four CPUs, 1 GB swap and automatic cache reclamation, plus a final
`docker-compose.laptop.yml` overlay. Eleven application/data containers are
healthy; real browser storage/evidence and PostgreSQL/Redis checks passed. See
[the current laptop startup commands](SETUP_GUIDE.md#8-gb-laptop-bounded-dockerwsl-profile).
The model is not loaded in this constrained Docker VM. Full Step 5 readiness
correctly remains unavailable until an original-BF16 M10 endpoint is ready.

Upstream references: [original checkpoint](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct),
[Qwen2 Transformers implementation](https://huggingface.co/docs/transformers/model_doc/qwen2),
[official PyTorch installation variants](https://pytorch.org/get-started/previous-versions/).

## Local and private-host execution

Normal development/CI continues using `requirements.lock.txt` and
`requirements-dev.lock.txt`; those files do not install model packages or weights.
The default Step 2 mock paths remain explicitly mock. Step 5 requires both
`WORKFLOW_MODE=step5` and a real private M10 service using `SCORER_MODE=base`.
Hosted substitution, paid search, training and quantization are disabled.

The separate Python 3.12 CPU environment has now been created and installed on
this laptop. These commands reproduce that setup; the model benchmark remains
blocked by available RAM. Use an adequately provisioned host for full inference:

```powershell
python -m venv .venv-model
# Use uv installed on the selected host; CPU lock cannot install CUDA packages.
uv pip install --python .venv-model/Scripts/python.exe -r requirements.lock.txt
uv pip install --python .venv-model/Scripts/python.exe --torch-backend cpu -r requirements-model.lock.txt
.venv-model/Scripts/python.exe scripts/benchmark_base_model.py --device cpu
```

`--download` explicitly opts into the approximately 3 GB original weight download;
omit it to use an already cached checkpoint. The script requires 8 GiB free disk
before downloading and checks RAM/GPU support first. Outputs go to ignored
`output/step5/model-benchmark.json`. Non-verified/unsafe probes exit with code 2.
The production adapter only reads its local cache and never downloads on startup.

On Linux with a compatible native-BF16 NVIDIA GPU/driver, use the CUDA lock:

```sh
python3.12 -m venv .venv-model
uv pip install --python .venv-model/bin/python -r requirements.lock.txt
uv pip install --python .venv-model/bin/python --torch-backend cu126 -r requirements-model-cuda.lock.txt
.venv-model/bin/python scripts/benchmark_base_model.py --device cuda:0 --download
```

Kaggle can run these Linux commands against a copy of this repository in a
notebook, after explicitly selecting an accelerator and enabling downloads.
The GPU probe may reject the accelerator if native BF16 is unavailable. Do not
change dtype or quantize to bypass it. A notebook benchmark is **not** a live
application endpoint and does not close the application acceptance gate.

After a successful model-only benchmark, launch a single M10 process on the
private host. For example, with the model environment activated:

```sh
SCORER_MODE=base MODEL_LOAD=true MODEL_DEVICE=cuda:0 \
python -m uvicorn services.scorer.app:app --host 127.0.0.1 --port 8010 --workers 1 --no-proxy-headers
```

Use an existing private tunnel/network to reach this origin from the application
host. Bind to that private interface only when required, restrict inbound access
to the application, and keep the model off the public Internet. `/health` reports
configured provenance; `/ready` returns 200 only after actual loading. Configure
`STEP5_SCORER_URL` to the reachable private HTTP origin (no credentials, query or
path). This does not authorize setting up public tunnels or paid hosting.

Generate a separate random `WORKFLOW_SERVICE_TOKEN` of at least 32 characters in
ignored `.env`, shared by M2 and M3 only; do not reuse session or provider tokens.
Once the private model is ready, an adequately provisioned application host can
start the opt-in overlay:

```sh
docker compose -f docker-compose.yml -f docker-compose.evidence.yml -f docker-compose.step5.yml \
  --profile app --profile evidence --profile step5 up -d --build \
  gateway orchestrator ideation validation-agents verdict-engine
```

This starts required profile/knowledge/niche migrations additively, preserves
volumes and does not start ingestion, mock scorer or download weights. Start the
existing web UI separately using its README. No new internal service ports are
published. Step 5 configuration syntax was checked without starting Docker.
Docker Compose must support `!override` (v2.24.4+).

## Public and internal contracts

The browser calls authenticated M1 only. The server obtains the student profile
from M2; browser-supplied scores, gate facts and ownership are rejected.

| M1 endpoint | Behavior |
| --- | --- |
| `GET /workflows/ready` | Checks Step 5 runtime, exact model metadata and dependency readiness; 503 when unavailable |
| `POST /discover` | `{niche?: string|null}` → 202 `{run_id,status:"queued"}` |
| `POST /validate` | `{idea:{title,text,source:"own"},idea_id?:UUID}` → accepted run; existing IDs must be owned |
| `GET /runs/{id}` | Owner-only `step5.v1` durable state, real events/results/error |
| `GET /runs/{id}/events?after=N` | Owner-only ordered persisted events after sequence N; polling, not simulated streaming |
| `POST /runs/{id}/answer` | `{text}` resumes clarification with 8–300 words |
| `POST /runs/{id}/cancel` | Cancels owner run; terminal snapshots remain intact |
| `GET /evaluations?limit=20` | Owner-only most recent immutable evaluations, maximum 100 |
| `GET /ideas/{id}/evaluations` | Owner-only ordered evaluation history |
| `POST /ideas/{id}/whatif` | `{baseline_version,text}`; stale baseline 409; reruns all six scorers and persists a new text/evaluation version |
| `GET /compare?first=UUID&second=UUID` | Latest stored evaluation for each owned idea; indicates configuration compatibility |

Start requests accept an optional UUID `Idempotency-Key`. M3 maps it into the
authenticated user's namespace and rejects reuse for a different body. Persistence
also deduplicates retries. A new UI submission creates a new key. Automatic retry
of a what-if after its baseline has changed is intentionally rejected; review the
newest history rather than overwrite a newer scope.

M2 internal `/internal/workflows/{id}` and `/internal/evaluations` require the
dedicated service token. Other internal contracts are M6 `/search` and `/cards`,
M7 `/analyze`, M8 `/discover`, M9 `/assess`, M10 `/score` and `/generate`, and M11
`/verdict` and `/whatif`. Each service provides `/health` and `/ready`.
`shared/decision.py` and `shared/scoring.py` are the source schemas. Strict browser
response parsers live in `services/web_ui/src/services/product-contracts.ts`;
the audit snapshot retains additional server-owned context. Errors use the
existing request-ID error envelope. No model text is rendered as executable HTML.

## Deterministic decisions and explicit assumptions

M11 reads `config/verdict-v1.json`. Gate order is evidence → feasibility → risk →
duplicate, before aggregate scoring. Evidence requires at least three independent
documents across two platforms. Canonical URL normalization and near-identical
text detection deduplicate mirrors/chunks; this is a bounded heuristic and cannot
prove distinct publishers or detect all semantic syndication. Whole quotations
are selected by relevance order with platform diversity; no decisive quotation
is silently truncated to fit the model context.

Hours/week is **per person**. Available team person-hours equals hours/week ×
weeks × team_size, multiplied once. M9 uses an explicit versioned prototype
planning allowance (32h base plus named scope-component allowances), not model
arithmetic or measured delivery performance. Skill overlap is lexical; unavailable
trend information remains unassessed. These estimates require team calibration.

Risk/duplicate assessments are limited to retrieved public evidence, with cited
scorer confidence at least 0.6. Sensitive scope or an abstention remains unknown.
Blocker/product facts must quote source text; a duplicate must also match a
canonical product name and conservative scope-term overlap. This is minimal
extractive validation, **not** a complete semantic critic or exhaustive product
search. Unknown gates yield INSUFFICIENT_EVIDENCE. No human/legal/safety clearance
is implied by a passing retrieval-scope gate. Review these heuristics before
accepting live recommendations; full M12 remains Step 6.

After gates: weighted score is Σ(weight × score)/5; thresholds are 70/50, first
five dimension floor 1.5 (learning excluded), confidence floor 0.5. Confidence is
0.7 × mean dimension confidence + 0.3 × min(1, independent_documents/5).
Extractive negative objections reduce a dimension by 0.5 and confidence by 0.1,
maximum two independent objections per dimension; repeated/overlapping quoted
claims cannot double-count. Scores/confidence clamp at zero.

Sensitivity has twelve ±20% relative weight perturbations with proportional
redistribution, plus ±1 on the **least confident** dimension (detailed PDF §5.3;
canonical order breaks ties). BORDERLINE is a stability flag, never a verdict
replacement. Gate failures/unknowns have NOT_ASSESSED sensitivity. The official
portfolio worked example produces 70.5; reducing feasibility weight 25→20 yields
69.8667 and PIVOT. Hypothetical single-dimension score projections search 0.1
increments; suggested evidence/scope actions do not guarantee a score increase.
Applying actual scope changes performs a fresh evaluation with immutable history.

## Remaining acceptance work

1. Provision an unchanged original-model BF16 host with adequate native support.
   The laptop's CPU packages and verified weight cache are prepared; reproduce
   their exact versions on that host rather than substituting precision/model.
2. Run the benchmark, record actual peak RSS/VRAM/free RAM/latency and swapping
   observability. Windows swap counters may be unsupported; zeros are not proof.
3. Run real Discover, Validate, clarification, insufficient-evidence, failure,
   history/compare and what-if browser journeys using actual M6 and M10. Check
   context fit, valid JSON rate, evidence support, latency and gate quality.
4. Real PostgreSQL/Redis checks, capped Compose startup, clarification restart,
   model-offline failure and six application-image critical scans now pass.
   Full-model serving/image and live AI checks remain pending; the controlled
   scorer fixtures do not substitute for them.
5. Obtain actual counterpart review, publish only when authorized, run CI, and
   merge through protected PRs. No reciprocal review has been fabricated.

LoRA/fine-tuning, full M12 semantic criticism/guardrails, M13 telemetry/costs,
paid/deep collection, budget approvals and deployment remain Step 6 or later.

## Step 6 handoff (not implemented)

- Collect at least 300 idea/evidence/dimension examples covering all six rubrics
  and score levels; authorized hosted labeling must have explicit budget/egress.
- Both members manually check at least 60 examples. Split by idea to prevent
  leakage; keep the official verdict threshold tuning set separate from training.
- Use standard PEFT LoRA on the unchanged BF16 base, never QLoRA or quantized
  exports. Record dataset hashes, split IDs, hyperparameters, package versions,
  actual GPU/dtypes, resource use and adapter/checkpoint provenance outside Git.
- Compare base, fine-tuned and authorized hosted outputs on held-out hand-checked
  cases: MAE, within-one-point rate, valid JSON, supported citations, latency,
  cost and an explained failure. Current adapter/model has no fine-tuned claim.
- If native BF16/LoRA does not fit the allocated Kaggle accelerator, report that
  blocker or use suitable hardware. Do not change precision to manufacture success.

Proposed human-review groups: “Add deterministic verdict rules and shared
evaluation contracts”; “Connect evidence-backed agents to original BF16 Qwen”;
“Persist owned evaluations and expose workflow actions”; “Connect the research
workspace to stored verdicts and versioned what-if results”. These are proposed
review titles, not existing commits/PRs or fabricated teammate contributions.
