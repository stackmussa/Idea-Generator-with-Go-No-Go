# Official requirements checklist

The delivery statuses below are the original 2026-11-29 audit snapshot, not a
current completion report. Current implementation and verification are recorded
in [STEP5.md](STEP5.md). The current Step 5 laptop profile uses the verified
Qwen2.5 3B Instruct Q8_0 artifact through native Windows Ollama. Instructor
confirmation of the 3.09B count and research license is pending. Step 6 model
training and evaluation have their own acceptance requirements.

## Current Step 5 acceptance

- [x] Exact local model identity, real M8 agent sequence, and repeated supported competition judgment verified.
- [x] Real browser Validate reached all six dimensions and persisted an insufficient-evidence verdict.
- [x] Model-offline failure returns no fabricated evaluation. Deterministic verdict regression checks pass.
- [ ] Stable evidence-supported browser Validate with clarification, both Discover modes, scored history/comparison, and a real what-if version on the final revision.
- [ ] Hosted CI on the final integration, genuine counterpart review, applicable instructor confirmation, and merge.

Audited 2026-11-29 (Asia/Karachi). Project: Idea Generator with Go / No-Go, CS4032.

Sources read completely: [Project.pdf](../Project.pdf), 6 pages (D), and [Project_Guide.pdf](../Project_Guide.pdf), 8 pages (G). Page/section references below refer to those originals. The proposed execution plan is secondary to them.

An unchecked item is pending or only partly prepared. A checked item has observed evidence; documenting a requirement does not complete it. Existing plans and infrastructure are not implemented product features. This audit assigns no teammate ownership. See [ENVIRONMENT_AUDIT.md](ENVIRONMENT_AUDIT.md) for live observations and the maintained progress/instruction record.

## Product capabilities and workflows (D pp.1-3)

- [ ] U1: Register/login; persist/edit profile; profile changes affect recommendations.
- [ ] U2: Discover generally or in a niche; ranked ideas, verdicts and short reasons.
- [ ] U3: Live running-agent, tool-call and spend display.
- [ ] U4: State expensive-search cost and wait for approval before exceeding budget.
- [ ] U5: Validate own/generated ideas; ask only questions capable of changing the result.
- [ ] U6: Verdict card with gates, six scores, evidence links, weights, confidence and stability.
- [ ] U7: Explain what would make an idea GO; applying a change creates a rescored version 2.
- [ ] U8: Challenge a claim; critic checks evidence and defends/removes claim.
- [ ] U9: History, versions and comparison across all six dimensions.
- [ ] U10: Explain missing evidence and abstain rather than guess.
- [ ] Discover: profile/niche -> M7/M6 trends -> M8 Ideator/Gap Analyst/Skeptic -> M12 supported objections -> Validate survivors -> ranked cards. Maximum three debate rounds; evidence-defeated ideas dropped.
- [ ] Validate: intake/profile/clarification -> retrieval and scouts -> four parallel scorers -> computed features/model scores -> M11 -> challenge/critic -> stability/what-if -> card, trace and cost.

## Module obligations (D pp.3-4; G pp.1-3)

| Module | Required behavior | Current delivery |
|---|---|---|
| M1 UI/API Gateway | Only entrance; login/chat/progress/cards/approval/history; runtime API address, validation, rate limits, component tests | Pending |
| M2 Profile/Session/Cache | Postgres persistence/migrations; route/service/repository layers; Redis TTL caches with profile/rubric versions and visible hits | Infrastructure only |
| M3 Orchestrator | Testable state machines, parallelism, bounded retries/timeouts, budgets/approval pauses, selective reruns, traced decisions | Pending |
| M4 Scouts | 3+ permitted public sources; scheduled CronJobs and on-demand; source rate limits/failure handling; all external access through M5 | Pending |
| M5 Tool Layer | Controlled external exit, connectors, domain allow-list, robots/terms, rate limits/cache/backoff, sanitizer, enforcing NetworkPolicy | Final service pending |
| M6 RAG | Hybrid search plus reranking, date/source/niche filters, citation IDs, freshness/coverage, 20+ handwritten queries | Vector infrastructure only |
| M6i Ingestion | Idempotent dedupe/clean/chunk/embed/index; 1,500+ cards from 3+ sources | Pending |
| M7 Analyst | Named niches, monthly time series, rising/flat/saturated trends, gaps for M8/M9 | Pending |
| M8 Ideation | Ideator/Gap Analyst/Skeptic, bounded debate, profile fit, cited gaps and evidence-based rejection | Pending |
| M9 Validators | Four parallel scorers with own rubrics/tools/schemas; computed features plus judgment; all six dimensions; evidence IDs or abstention | Pending |
| M10 Model | Fine-tuned open 1B-3B LoRA/QLoRA model; separate container, schema output, hosted fallback | Pending |
| M10t Training | Offline data/training/evaluation/model pipeline; data/scripts/settings/commands in repository | Plan only |
| M11 Verdict | Deterministic code, no LLM, ConfigMap rules, gates/scores/confidence/challenges/sensitivity/what-if, unit tests | Starting configuration only |
| M12 Guardrails | Claim/evidence checks, input rail, fetched-data injection defense, over-budget approval | Pending |
| M13 AgenticOps | Run traces, replay, budgets, prompt/rubric registry, evaluation/drift/dashboard | Pending |
| M14 Platform | Protected GitHub PRs, Actions, Jenkins delivery, per-module images, whole-system Kubernetes rollout/rollback | Foundation subset |

Each module is its own deployable unit with its own Dockerfile. Six distinct images is a minimum, not permission to omit modules. Every service exposes /health and /ready. Browser access is through M1.

## Deterministic scoring and verdicts (D pp.4-6; G p.7)

- [ ] Six dimensions: demand_pain, competition, differentiation, feasibility, risk, learning/portfolio. Each score 0-5, higher better; confidence 0-1, real evidence IDs, features/reason/rubric/model.
- [ ] Gates first: evidence requires 3+ independent sources on 2+ platforms or INSUFFICIENT EVIDENCE; feasibility requires effort within available hours or NO-GO with gap; legal/safety blocker gives NO-GO naming blocker; same-core-feature/same-user duplicate gives NO-GO naming product unless differentiation >=3.
- [ ] High scores cannot override failed gates. Identical input/config gives identical output; no LLM chooses or adjusts the verdict.
- [ ] Score = sum(weight * score)/5 on 0-100; weights sum to 100.

Starting presets, in dimension order above:

| Goal | Demand | Competition | Differentiation | Feasibility | Risk | Learning |
|---|---:|---:|---:|---:|---:|---:|
| Startup | 25 | 20 | 20 | 15 | 15 | 5 |
| Portfolio | 15 | 15 | 15 | 25 | 10 | 20 |
| Course project | 10 | 10 | 15 | 35 | 10 | 20 |

- [ ] Starting T_go=70, T_no=50, first-five dimension floor=1.5. GO requires >=T_go and no applicable floor breach; intermediate score/floor breach gives PIVOT naming weakest dimension; below T_no gives NO-GO. Tune/justify final values.
- [ ] Confidence = 0.7 * mean dimension confidence + 0.3 * min(1, sources/5); below 0.5 abstains.
- [ ] Each supported accepted objection lowers matching score 0.5, maximum total 1.0, and confidence 0.1. Discard unsupported objections.
- [ ] Sensitivity: each weight +/-20%, redistribute difference among others; least-confident score +/-1 under detailed section 5.3; changed verdict produces BORDERLINE with flips shown.
- [ ] Keep verdict GO/PIVOT/NO-GO/INSUFFICIENT_EVIDENCE separate from stability STABLE/BORDERLINE.
- [ ] What-if finds smallest verdict-changing improvement; applying creates version and reruns affected scorers/engine.
- [ ] Tests cover every gate, threshold/floor/confidence edge, sensitivity and what-if. Worked portfolio example: 70.5; feasibility-weight perturbation ~69.9; competition improvement 73.5 and ~73.1 under same perturbation.
- [ ] Versioned rubric per dimension, every anchor 0-5 and >=1 worked example per level; features and output schema specified.

Ambiguities: D p.5 Figure 4 says weakest score, while section 5.3 says least confident. Earlier user delegated interpretation to the requirements; existing decision 001 follows section 5.3. This audit makes no new ruling. Four scorer roles do not explicitly allocate learning; define that contract before coding. Independent-source counting, tie/clipping details and smallest-change metric also need implementation definitions; no invented official numbers.

## Data and APIs (G pp.1-3)

- [ ] Define shared JSON schemas once; validate every input/output; retain links card->niche, chunk->card, claim->real evidence.
- [ ] Postgres: users(id,email,password hash,created_at), profiles, ideas(user/title/own-or-generated), idea_versions(text/version/date), verdicts(score/confidence), dimension_scores(evidence), approvals, traces_index, conversations.
- [ ] Knowledge entities: cards(id,name,one_liner/summary,problem,customer,niche), card_sources(platform,url,fetched_at), niches(size/trend_slope), niche_stats(month,launches,mentions), ingestion_runs(source,added,dropped); vector records(chunk_id,card_id,embedding,date).
- [ ] Card JSON: id,name,summary,problem,customer,niche_tags,stage,funding_usd,source,url,published_at,fetched_at,text.
- [ ] Profile: user_id,skills,hours_per_week,weeks_available,team_size,compute,goal,interests; goals startup/portfolio/course_project.
- [ ] Evidence: evidence_id,card_id,quote,source,url,retrieved_at; citation form card_id#chunk.
- [ ] Dimension score: dimension,score,confidence,evidence_ids,features,reason,rubric_version,model.
- [ ] Verdict: idea_id,version,run_id,verdict,stability,score,confidence,gates,weights,thresholds,scores,weakest_dimension,what_would_make_go,sensitivity,versions(engine/rubrics/profile_weights).
- [ ] Trace: run_id,step_id,parent_step,agent,kind,tool,input,output,tokens_in/out,cost_usd,latency_ms,retries,model,cache_hit,error,ts.
- [ ] Version prompts/rubrics; store traces/*.jsonl and eval/results/*.json appropriately, without secrets.

| Capability | Required interfaces (document any naming differences) |
|---|---|
| Auth/profile | POST /auth/register, /auth/login; GET/PUT /profile |
| Runs/events | POST /discover, /validate -> run ID; GET /runs/{id}, /runs/{id}/events using SSE/WebSocket |
| Clarification/approval | POST /runs/{id}/answer, /runs/{id}/approve |
| Challenge/what-if | POST /ideas/{id}/challenge, /ideas/{id}/whatif |
| History/comparison | GET /ideas, /ideas/{id}/versions, /compare |
| Operations | /health and /ready per service; GET /metrics |
| M5/M6 | POST /fetch; POST /search with filters and ranked evidence IDs |
| M10/M11 | POST /score; POST /verdict and /whatif |
| M12/M13 | POST /check; POST /trace, GET /runs/{id}/trace |

Application APIs remain pending. A healthy smoke server is not these capabilities.

## RAG, public data and ethics (D pp.3-4; G p.4)

- [ ] 1,500+ cards, 3+ permitted public sources; official APIs first. HN, GitHub, Reddit, Product Hunt and YC are examples, not a mandate for all five.
- [ ] Review terms/robots/rate limits; clear User-Agent, cache/backoff, source failures; no private/login-restricted data.
- [ ] Preserve URLs/platform/dates/attribution; keep only needed public data and an allowed snapshot for reproducibility/outages.
- [ ] Idempotent dedupe -> extraction/cleaning -> chunks retaining IDs -> embeddings -> index -> hybrid search -> rerank -> filters/freshness/coverage.
- [ ] 20+ handwritten queries, recorded retrieval baseline, CI regression gate; no invented card counts or metrics.
- [ ] Every displayed claim traceable; fetched instructions remain data; only M5 fetches externally.

## Fine-tuning and evaluation (D p.4; G p.4)

- [ ] Open 1B-3B base model with LoRA/QLoRA; cloud/free GPU training per guide (Colab/Kaggle examples); PEFT with TRL or Unsloth as options. Instructor confirmation is pending for the nominal 3B Qwen checkpoint's 3.09B count and research license. See [Step 5](STEP5.md).
- [ ] 300+ idea/evidence/dimension examples across six dimensions/all levels; draft hosted labels; manually check/correct >=60, mark checked examples and use for evaluation.
- [ ] Split by idea, not row; no train/test idea overlap; no training on verdict-tuning set. Example 80/20 is illustrative.
- [ ] JSONL messages with system rubric, idea/evidence input and assistant JSON score/confidence/real evidence_ids/reason.
- [ ] Commit allowed data/scripts/commands/settings: base model, rank, learning rate, epochs, batch size; monitor validation loss; merge adapter into base. Quantization/GGUF optional.
- [ ] Separate /score,/health,/ready container; validate outputs; retry invalid output once then hosted fallback and trace.
- [ ] Compare base/tuned/hosted against checked held-out examples: MAE, share within 1 point, valid JSON, real evidence IDs, latency and cost per score.
- [ ] Include failure case where tuning did not help; store weights in release/registry, never Git; reproducible loading documented.

## AgenticOps, tests and verdict calibration (G pp.4-5,7)

- [ ] Trace every agent/tool/model step under run ID; replay recorded tool results.
- [ ] Orchestrator/tool layer enforce token/page/step/cost caps; stop/approval above budget.
- [ ] Version prompt/rubric registry, record versions in verdicts, reevaluate changes.
- [ ] Harness: labelled verdict agreement/confusion matrix; tool/evidence/budget/injection behavior; Kubernetes Job and nightly Jenkins.
- [ ] Each ingestion yields freshness/niche coverage/verdict-distribution drift.
- [ ] Dashboard cost/verdict, agent latency, cache hits, fallbacks, approvals, blocked injections; Prometheus/Grafana OR metrics-reading page.
- [ ] Record/replay at least invalid scorer JSON, tool timeout, empty source, poisoned page; routine tests avoid live paid calls.
- [ ] Separate human-labelled verdict/profile set with clear GO/NO-GO, borderline/thin evidence; record label authors; independent labels/reconciliation recommended.
- [ ] Before/after calibration confusion matrices; report false GO on human NO-GO separately; avoid overfit, final versioned ConfigMap weights/thresholds/floors.

## Technology, Git and delivery (D pp.1,4,6; G pp.3,5-7)

Mandatory: GitHub, Actions, Jenkins, Docker, Kubernetes, RAG, fine-tuning, AgenticOps; Postgres/Redis and vector storage are specified. Python 3.12 is the guide example. FastAPI/Pydantic, React/TypeScript, Qdrant, Helm, a particular model/provider and particular monitoring products are choices, not all mandated packages.

- [x] Existing repository/access/protected main verified; PR + one approval + strict foundation/image-security/secret-scan checks; admins enforced; force push/deletion disabled.
- [ ] Both members commit/review and explain whole system; issue per task linked to PR; short single-purpose branches; conventional commits.
- [ ] Deliberate safe merge-conflict PR resolved with screenshot.
- [ ] Full required PR gates: lint/types, verdict unit tests, UI component tests, retrieval quality, Docker build/scan, Kubernetes manifest validation. Current foundation covers only a subset; YAML parsing is not Kubernetes schema validation.
- [ ] Per-deployable images/Dockerfiles (>=6), multistage application builds, non-root, pinned dependencies/base, .dockerignore, commit-SHA tags, CI scan; not latest-only.
- [x] Existing local Compose Postgres/Redis/vector foundation inspected; currently stopped, not a whole-system deployment.
- [ ] Jenkins after merge: checkout, SHA build/tag, registry push, test-cluster deploy/smoke; nightly full evaluation vs baseline; fail stops promotion. Credentials outside Git; laptop webhook needs documented polling/tunnel. Existing file is partial.
- [ ] Whole system Kubernetes: namespace/single ingress, module Deployments/Services, Postgres/vector PVCs, persistent Redis when needed, API HPA, scout/ingestion CronJobs, evaluation/model-import Jobs.
- [ ] ConfigMaps rules/budgets/rubrics, Secrets credentials, /health,/ready probes, measured requests/limits using workload metrics.
- [ ] Enforcing CNI; default-deny egress, explicit DNS/service traffic, only M5 external egress, UI reaches API only; prove non-M5 denied/M5 succeeds. Existing smoke proof is not final app isolation.
- [ ] JSONL stdout/trace volume, metrics/dashboard; RollingUpdate maxUnavailable=0; demonstrate rollout/rollback and resulting health.

## Submission and team records (D p.6; G p.8)

- [ ] GCR submission: accessible repo code, Dockerfiles/workflows/Jenkinsfile/k8s, allowed training data/scripts, rubrics/eval sets, reproducible README.
- [ ] PDF report <=10 pages excluding screenshots: summary/architecture changes/diagram; verdict design/rubrics/weights/thresholds/matrices/worked example; KB sources/counts/retrieval; tuning data/settings/comparison/failure case; AgenticOps; platform/pipeline/Kubernetes/resource measurements; limits/next steps.
- [ ] Genuine captioned evidence: protected main and checked PR; merge conflict; green AND failing Actions; green AND failing Jenkins; pods; rollout AND rollback; NetworkPolicy denial/success.
- [ ] UI evidence: profile, Discover, verdict, challenge, what-if v2, insufficient evidence; trace/dashboard/drift; retrieval/model comparison.
- [ ] AI log: tool/request/output, human changes and why; >=3 decision records <=1 page each, context/options/decision/reasons/cost/AI use. Existing drafts still need human review.
- [ ] Signed contribution table matching actual Git history, authored/reviewed PRs and hours; both understand all code. No ownership assignment in this audit.

## Handoff

Extraction is complete; the application is not. Update status only with real commit/PR/test/data evidence; no guessed completion percentage. Maintain the user-instruction/progress record in ENVIRONMENT_AUDIT.md, avoiding duplicate trackers and raw prompt dumps. These audit edits are local and uncommitted; this task authorizes no push.
