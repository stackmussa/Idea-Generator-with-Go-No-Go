# Final project report

CS4032 Software Construction and Development | Idea Generator with Go / No-Go
Mussa Raza and Nisar Ahmad | FAST National University

## Summary and architecture

The system recommends and evaluates student project ideas using public evidence and an explicit rubric. The implementation moved the web interface earlier in the delivery sequence and uses same-origin API routing. Local scoring runs through Windows Ollama to fit laptop resources. The final tuned model remains an optional experiment.

Browser -> production web UI -> gateway -> profile and orchestrator
Orchestrator -> retrieval and niches -> ideation and validators -> scorer -> deterministic verdict and Critic -> saved result and trace
PostgreSQL stores profiles, evidence and evaluations. Redis stores sessions. Qdrant serves vector retrieval. M5 controls public-source access. See docs/ARCHITECTURE.md and decisions 001-004 for responsibilities and tradeoffs.

## Verdict design

M11 applies deterministic gates before weighted scores. The current GO and NO-GO thresholds are 70 and 50. The score floor is 1.5 and confidence floor is 0.5. Sensitivity analysis perturbs the least-confident dimension. Six rubric dimensions cover demand, competition, differentiation, feasibility, risk and learning. The ordered course-project weights are 10/10/15/35/10/20, emphasizing feasibility. Rules are versioned in config/verdict-v1.json and mounted through a Kubernetes ConfigMap.

Worked example: the base-model offline dictation idea completed in Step 6H with five citation-backed dimension scores and a competition abstention. M11 saved an INSUFFICIENT_EVIDENCE verdict and version 1 appeared in History. The example demonstrates evidence handling and deterministic output, with no claim of prediction quality. The preset is untuned. A human-labeled verdict tuning set and comparable before/after confusion matrices remain unavailable.

## Knowledge base and evaluation

The saved Step 7E checkpoint reports 1,546 cards, comprising 1,250 StackExchange, 156 GitHub and 140 Hacker News records. The niche analysis classified 1,185 cards. Populated search returned five results. Step 7B recorded Recall@5 and MRR@5 of 1.0 on the 20-query synthetic regression set. Synthetic metrics and the populated query are separate observations. Qdrant index publication was reported by the prior session and was not independently confirmed after the cluster became unstable.

## Fine-tuning and serving

QLoRA training used Qwen2.5 3B, two T4 GPUs, three epochs, learning rate 0.0002, rank 16 and 72 optimizer steps. The finalized package has 192 training, 48 validation and 60 held-out examples. Mussa and Nisar each manually reviewed 30 held-out examples. Training loss was 0.313831 and last recorded validation loss was 0.185820. Coverage omits score level 5.

| Held-out measure | Base Q8_0 | Final tuned Q8_0 |
| JSON parseability | 59/60 | 39/60 |
| Numerical scored pairs | 19 | 0 |
| MAE | 1.7368 | Unavailable |
| Strict DimensionScore validity | 0/60 | 0/60 |
| Mean local generation latency | 13.04 s | 21.87 s |

The tuned model did not help in the focused runtime case: M10 rejected both its first answer and correction. It remains experimental. The pinned base scorer is the default. Hosted comparison, valid live hosted fallback and actual per-score costs remain unavailable. Public training scripts and manifests are in the repository. The private dataset and weights were excluded from the bundle.

## AgenticOps and verification

M13 records model attempts, retries, measured usage, costs when available and explicit missing values. A Step 6H 100-token ceiling paused dispatch and owner decline canceled the run. The completed local Validate recorded 5,050 input and 582 output tokens, one retry and no fallback. M12 evidence and injection controls were checked with targeted tests. Step 7D documented 41 frontend unit tests, deployed browser routing, session revocation and both themes.

The Step 7E cluster checkpoint recorded failed Validate and Discover runs, zero saved evaluations and insufficient drift data. Live cluster What-if and Challenge remain unverified. The takeover observed 9/12 Deployments and 3/3 StatefulSets ready. Knowledge, niches and the orchestrator were unready and recovery commands timed out. The restored data stores were preserved.

## Delivery platform and remaining work

Step 7A built and checked the production web image. Step 7B documented healthy workloads, bound PVCs, migrations, Calico policy enforcement, rollout and rollback on Minikube. Resource settings started from Compose limits and observed pod behavior; load capacity was not benchmarked. Knowledge probe timeouts and restarts under the 3 GiB VM limit prompted targeted resource and timeout changes, which await verification.

Jenkins build #2 deployed successfully, #3 passed synthetic retrieval, and #4 intentionally failed then rolled back with a green smoke check. The exact pre-build image rollback refinement was syntax-checked only. The Ingress controller was disabled to conserve RAM; port-forward was used. The next acceptance work is to stabilize the cluster, verify the remaining journeys and demonstrate full release evidence.

## Submission evidence

Repository: https://github.com/stackmussa/Idea-Generator-with-Go-No-Go
Merged deployment work: PRs #49-#52. Takeover baseline: 0232026.
See the companion traceability checklist, screenshot index, signed contribution form, AI usage log, and architecture decision records. Blank signature lines require the two team members to sign before upload.
