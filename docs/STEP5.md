# Step 5 implementation and acceptance record

## Qwen2.5 3B migration

The Step 5 local target is now `qwen2.5:3b-instruct-q8_0`, served by native
Windows Ollama on loopback. See [the model manifest](../config/model-qwen-base.json)
for the full registry manifest SHA-256, exact artifact size (3,285,485,678 bytes),
and optional original BF16 revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`.
The official 3B checkpoint reports 3,085,938,688 parameters. New M10 results
identify their verified artifact and inference settings. Historical evaluations
retain their original model labels. M11 remains deterministic.

The [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE)
limits use to noncommercial research or evaluation. Redistribution requires a
copy of the agreement, notices on modified files and the specified attribution.
Commercial use requires a separate license. Weights are local. Instructor
confirmation is pending for the research license and the nominal 3B model's
actual 3.09B count against the assignment's 1B–3B open-model requirement.

On December 4, 2026, native Ollama 0.40.19 downloaded the exact artifact and its
local tag, complete digest, size, architecture, precision and parameter count
matched the independent registry and upstream metadata. Ollama was listening on
Windows loopback. The upgraded i7-8665U reports 16 GB RAM, with 3.35 GiB free
before Docker or model inference at baseline. Windows pagefile allocation was
16 GiB. The model-only preflight measured 2.43 GiB free during local browser
regression and blocked before weight loading. It requires 4.56 GiB before
starting, using artifact size plus a 1.5 GiB headroom target.

The shared WSL2 cap was changed to 3072 MB while Docker was stopped. Other WSL
settings were preserved. The original file is backed up as
`.wslconfig.bak-step5-qwen3b` in the Windows user profile. Docker reported
3,051,937,792 bytes (2.84 GiB) of usable VM memory. Starting Docker alone dropped
available Windows memory to 1.04 GiB, so Docker and idle WSL were stopped.

**Real cold JSON smoke passed** after reclaiming the idle VM. At 4.57 GiB free,
the 3B model loaded using CPU only and returned the exact requested JSON at
2,048 context. Elapsed was 11.72 s, including 8.84 s model load. Ollama
recorded 25 input tokens and six output tokens in 0.98 s (about 6.15 tokens/s).
Peak host pressure left 1.38 GiB available, so the benchmark stopped before
three warm repetitions in that attempt. A later model-only retry started at
4.66 GiB free and passed. Cold elapsed time was 10.28 s, with a 7.48 s load.
Three identical warm JSON probes took 5.38, 3.13 and 3.25 s and generated
5.68, 6.22 and 6.09 tokens/s respectively. Minimum available RAM was 1.84 GiB.
These timings are for small probes.

After that smoke test, the exact superseded 1.5B Ollama tag and the
project-owned 1.5B BF16 snapshot (10 files, 3,098,973,447 bytes) were removed.
The observed free-disk increase was 4,745,768,960 bytes (4.42 GiB). Observed
disk deltas include concurrent disk activity and Ollama may share blobs.
Only the verified 3B tag remained in the local inventory. It was unloaded.

**Focused M10 scoring did not pass.** A real demand/pain request with three
saved, attributed Git excerpts across two platforms took 110.66 s. Its two
generated abstentions violated the confidence/evidence rules, so M10 returned
502. Available RAM fell under the headroom target and further requests stopped.
The structured score response now has separate supported-score and abstention
branches. Controlled tests pass. The revised schema still needs real inference
verification, including a non-null evidence-supported score.

**Live application acceptance remains open.** Registration/profile against
the 3B stack, relevant non-null scores, evidence-poor and clarification flows,
Discover, verdict/history/compare, what-if, and model-offline recovery have
not run locally on the upgraded host. Local browser layout, accessibility,
theme and error regressions passed (3 tests, 2 opt-in live cases skipped).
An initial estimate is 7–8 GiB free before starting both Docker and Ollama,
based on the separately observed memory drops and the headroom target.
This estimate requires measurement with the full stack.

Reports under ignored `output/step5/` are `qwen3b-installed.json`,
`qwen3b-model.json`, `qwen3b-model-retry.json`, `qwen3b-model-warm.json`,
`qwen3b-m10-scoring.json` and `qwen3b-cleanup.json`.
See [setup](SETUP_GUIDE.md#step-5-qwen-3b-local-inference) for reproduction.

## December 4 live acceptance follow-up

The running Qwen 3B and 12-container stack initially left 0.73 GiB of Windows
RAM available. Sampled resident usage was 3,266 MiB for the Ollama runner and
3,061 MiB for WSL. The containers used about 0.67 GiB combined. WSL's configured
budget stayed at 3072 MB, four CPUs and 1 GiB swap. Windows pagefile usage was
564 MiB, with a 755 MiB peak at the resource check. Chrome, Antigravity IDE and
ChatGPT had the largest desktop app working sets. Unloading the idle project
model and reclaiming clean WSL cache raised available host RAM without stopping
the database or other services. Immediately before the scorer probe it was
4.84 GiB. The model kept its verified Q8_0 weights, 2048-token context,
256-token output cap and one active inference.

Both original attempts hit the same validator message, `Abstention has no
confidence, score or evidence`, then returned HTTP 502. That validator rejects
null scores paired with nonzero confidence or nonempty citations, quotes or
gate facts. The archived HTTP response does not identify the individual fields.
After the schema
split, the same source-diverse Git excerpts produced valid demand/pain,
competition, differentiation, feasibility and risk abstentions over HTTP 200.
They took 80.08 s cold and 52.38–57.77 s warm. The observed first four decode
rates were 4.67–5.06 tokens/s. No valid non-null score or quoted supporting
claim came from those five completed requests. In particular, the competition
response missed the named desktop Git alternative in the evidence. Learning
stopped after 39.56 s when available host RAM dipped to 1.42 GiB. This was a
sequential M10 probe, which does not establish M9 or full browser latency.

The follow-up uses a concise rationale, compact input JSON and explicit guidance
on tentative competition scores when the supplied text names a direct alternative.
Exact citation and quote checks still apply. The laptop overlay reduces idle
residency to one minute. The adapter records queue wait, request duration and
Ollama token timings in the scorer log without prompt text. Sixty targeted
backend and deterministic verdict tests passed, with Ruff and mypy passing.
Local diagnostic artifacts are under `output/step5/`.

After M10 restarted and passed its real warm-up, the updated competition prompt
still overlooked the named alternative and abstained (64.08 s, 74 generated
tokens at 5.19 tokens/s). Learning returned a valid abstention on retry
(50.81 s, 71 generated tokens at 5.27 tokens/s). Both logged 0 ms queue wait
because this was a sequential probe. All six dimensions therefore returned
well-formed abstentions across the two attempts. Model recovery passed its
ready probe. Windows pagefile use reached 1,075 MiB during the later sampling.

A real one-candidate M8 run reached the Ideator. Its first generated JSON was
rejected because the candidate was null. The memory guard stopped the run during
the retry at 1.48 GiB free, after 143.30 s. No generated candidate reached Gap
Analyst or Skeptic. The follow-up uses separate schemas to require a candidate
from Ideator and Gap Analyst and permit a null objection from Skeptic. Model
citations and verbatim evidence checks remain mandatory.

The task-specific schema retry reached Ideator twice, but both answers hit the
256-token output limit. M10 returned 502 and M8 returned 503 after 173.53 s.
The minimum free RAM was 1.54 GiB. The two attempts decoded at 5.27 and 4.47
tokens/s, with no measured queue wait. The generation prompt now requests compact
one-line JSON and short fields to address the observed truncation. Thirty-three
focused scorer tests, lint and mypy passed after this prompt adjustment.

The compact-prompt M8 run returned HTTP 200 in 275.66 s with 2.19 GiB minimum
available Windows RAM. Ideator's first 158-token answer fit the output cap but
failed exact quotation validation. Its retry passed, as did Gap Analyst and
Skeptic. One candidate survived one debate round, with a problem excerpt copied
verbatim from Stack Exchange, three supplied evidence IDs, and no objection.
Its differentiation described the student's skills, which does not establish a
competitive advantage. This targeted single-candidate check verifies the agent
chain, with quality calibration and both full Discover flows still open.

Two repeated competition requests used a different idea with direct dictation
alternatives and speech recognition evidence from three documents across Hacker
News and GitHub. Both were valid abstentions with the same rationale, which
claimed there were no relevant alternatives despite the supplied sources. The
calls took 56.73 s and 13.56 s, with 2.85 GiB minimum free RAM and about
5.5 generated tokens/s. The shorter repeat reused prompt context. These are
repeatable quality failures, and the supported-score/citation path remains
unverified for that earlier prompt. Full reports include all supplied excerpts.

The evidence-first prompt then elicited a numerical judgment but failed
rationale-reference or output-budget validation. Short model-facing references
such as `E1` removed the need to repeat long source IDs in the output. The
adapter requires the references in the rationale, restores canonical IDs,
and still checks exact quotations against the supplied excerpts. Repeating the
same dictation competition request returned HTTP 200 and a real score of 3.0
with confidence 0.70 in both calls. Both cited the matching Hacker News
alternative. The three supplied documents span Hacker News and GitHub, while
the accepted rationale used one of them. The calls took 60.05 s and 19.39 s,
with 2.12 GiB minimum available RAM and no fake or partial score stored.

The real Chromium run verified registration, sign-in, profile save and M1's
reported model identity, then initiated Validate. It began with 2.07 GiB free
with Qwen loaded. The guard stopped M10 and unloaded Qwen at 1.44 GiB. The run
reached retrieval and scoring, then reported `model_or_dependency_unavailable`
after 12.48 s with zero evaluations. The browser command took 22.75 s and
reported one failure. Screenshots of model readiness and the failed state and
the JSON trace are in `output/step5/qwen3b-browser/`. The separate real
offline-model API test passed ownership, persisted failure events and absence
of fabricated evaluation results. This browser run did not reach verdict,
history, comparison, what-if, clarification or either Discover path.

The second browser attempt started with 5.66 GiB available and stayed above the
guard (1.97 GiB minimum). Three real scoring calls returned 200. The fourth
returned 503 when its shared queue/inference budget expired. Earlier completed
requests waited 0, 74.32 and 121.08 s in queue. M9 and M3 returned a genuine
dependency failure. The browser run lasted 234.36 s. Shared idea, profile,
features and evidence now precede dimension-specific inputs so sequential
scores can reuse the common Ollama prompt context. The scorer still allows one
active request and retains the same deadline and evidence validation. M9 now
cancels outstanding agent requests when an assessment fails so abandoned work
does not keep occupying M10's bounded queue.

On the next browser attempt, all six real M10 scores and the M9 assessment
returned HTTP 200. M3 passed the six abstentions to the deterministic M11 path
and persisted `INSUFFICIENT_EVIDENCE` in M2. The Validate flow took 178.88 s and
the whole browser test took 186.14 s. Available RAM bottomed at 1.67 GiB.
Ollama handled the first scoring call in 65.21 s and the five warm calls in
19.58–24.83 s each, with prompt evaluation falling from 50.23 s to 6.18–9.10 s.
The longest measured queue wait was 111.51 s and decoding ran at about
5.5–5.7 tokens/s. Playwright failed the acceptance assertion requiring a non-null
score, so this confirms a complete abstention path and persistence only.

The browser retry with the non-null dictation case passed readiness and real
retrieval but failed during six-dimension scoring at 235.67 s. The full test
took 250.12 s, with 1.72 GiB minimum available RAM. M10 rejected a hard-gate
claim that could not be matched to an exact excerpt and rationales that did not
name their evidence references. Retries then ran into the queue deadline. No
verdict was persisted on that run. The evidence and latency issues therefore
remain even when Windows has enough memory for a focused supported score.

The non-model gateway browser check reached draft history and comparison but
failed because M7 returned HTTP 503 at its 15-second analysis deadline. M6
returned all eight pages. The M7 change reuses compiled taxonomy patterns and
counts classified cards during grouping. On the saved 1,546-card corpus, a
classification plus analysis pass fell from 14.797 s to 0.781 s with the same
per-card labels, group memberships, trend labels and gap IDs. Those timings are
local compute timings. After rebuilding M7, the real gateway browser check
passed in 13.7 s, including niches, evidence, draft history and draft comparison.

The final local regression suite passed 216 backend/retrieval tests (nine
optional-service skips), 37 frontend tests, three synthetic browser regressions,
and the real gateway browser and offline-model API tests. Ruff, mypy, frontend
lint/type/build and Compose configuration checks passed. The genuine live Qwen
browser check above failed. PR #25 still requires Nisar's counterpart review.
The four hosted checks are green on the existing PR commit `d299b52`; the
follow-up changes are local and have not been run in hosted CI.

Nisar's remaining acceptance work is to make the six-dimension scoring path
reliably finish under the real queue budget while retaining citation checks,
then verify niche and general Discover end to end. Mussa's remaining browser
checks include a persisted non-null evaluation, clarification, verdict and
evidence details, scored history, comparison and what-if versions. Both
members still need to review and run CI on the final patch. Instructor review
of the 3.09B checkpoint and its license remains pending independently.

## Lightweight acceptance follow-up (December 4, 2026)

The previous browser failures exposed competing request deadlines and duplicated
citation fields. M9 still runs four logical agents covering six dimensions, with
one request dispatched to M10 at a time. The Ollama profile admits one active
workflow and generates one Discover candidate for the full debate and scoring
path. M3 includes clarification in the retrieval query as well as the scored
idea. The local scorer selects canonical stored excerpts via short references.
Optional risk or duplicate gate facts still require a verbatim supporting quote
that contains the named blocker or product. M11 remains deterministic.

The browser acceptance now combines clarification and Validate, makes one
scored what-if version, and reuses the two Discover runs for comparison.
Earlier real insufficient-evidence, recovery and M8 standalone results remain
recorded above. The guarded browser run started from 5.63 GiB with Docker up
and Qwen unloaded. It reached clarification, retrieval and scoring, then the
guard stopped M10 at 1.45 GiB available. No evaluation was saved. The local
regression pass reported 216 passed and nine skips for backend/retrieval, 37
frontend tests passed, and successful lint, type and build checks.

The first gateway-only run returned HTTP 200 from all six scorer calls and M9,
with zero queue wait inside M10. A transient public status 503 interrupted the
probe. The targeted replay persisted all six numeric scores and an M11 `GO`
(97.0, confidence 1.0, stable), and recomputing from the stored snapshot gave
the same decision. This is **not accepted scoring quality**. Qwen used full
confidence for several single-document claims and cited an unrelated source
for competition. The final scorer requires a verbatim supporting quote, rejects
single-document full confidence, and checks that top demand levels use repeated
evidence. Its focused suite passed 39 tests. The corrected scorer still needs
an accepted supported run. The live retest completed all six M10 calls with no
internal queue wait, and M2 stored `INSUFFICIENT_EVIDENCE` after six abstentions.
Some abstention explanations still overstated what the documents show. The
public terminal status read intermittently returned 503 even though the durable
run completed. PostgreSQL was used to confirm that stored outcome. The retained
diagnostic describes a disposable test evaluation, not a recommendation.

Niche Discover followed the complete real gateway path in 364.08 s. Ideator
needed one retry for exact wording. Gap Analyst and Skeptic completed, M9
returned all six dimensions, and M11 saved one version with
`INSUFFICIENT_EVIDENCE` after six abstentions. The gateway returned its terminal
state. This verifies niche Discover delivery without establishing non-null
scoring quality.

The first general Discover run failed after two Ideator paraphrases did not
match a supplied quote. The follow-up lets local Ideator and Gap Analyst
select a bounded stored excerpt instead of transcribing it, validates that
the selected source was cited, and retains the exact-text check. The local
Skeptic and verdict logic are unchanged. Forty focused scorer tests passed.
General Discover then completed through the gateway in 332.36 s. The three
generation agents ran without an output retry and saved one version with
`INSUFFICIENT_EVIDENCE` after six abstentions. The history endpoint returned
the saved evaluation. Reusing it for one real what-if produced version 2 of
the same idea in 158.95 s and retained `INSUFFICIENT_EVIDENCE`. PostgreSQL
confirmed the terminal version after the public status read returned 503.
The general and what-if session stayed above 2.18 GiB of available RAM. Live
comparison between two owned evaluated ideas and the complete browser session
remain pending, along with supported scoring quality.

Mussa's UI and niche changes are in PR #27 (`8ba3225`), based on integration
PR #25. All four checks passed on PR #27. The scoring and orchestration
changes are prepared in the local `feature/step5-scoring-reliability` worktree for Nisar's inspection and
publication. That branch is uncommitted. The integration PR still requires
genuine review and instructor checkpoint confirmation remains pending.

## Local acceptance after resource and reliability fixes (December 4, 2026)

After Mussa closed unused applications, Windows had 5.66 GiB available with
Docker running and Qwen unloaded. The 3072 MB WSL2 cap, four processors and
1 GB swap were retained because the stack needed the measured headroom. M2's
laptop container limit rose from 160 to 192 MB after a 149 MB working-set
reading; the other service limits and all named volumes remained intact.
During the final Chromium/model journey, spot readings stayed at or above
1.88 GiB available. After `ollama stop` the host had 3.88 GiB available. WSL
reported 1,640 MB available and 10 MB swap used. All twelve required
containers were running; eleven had Docker `healthy` status and Qdrant's
`/readyz` returned 200. No OOM kill was observed.

The earlier persistence timeout came from repeated character-level comparison
of long source documents in shared Pydantic validation. Profiling a saved
numeric verdict showed 13.48 s inside that check; matching word sequences
reduced local snapshot validation to 0.047 s and a container verdict replay
from 9.33 s to 0.30 s. M2, M3, M9, M11 and M1 were rebuilt with the corrected
shared validator. The workflow's 480 s M9 deadline remains below its 600 s
overall deadline. M3 now searches with the idea title plus at most three
distinct scope terms, avoiding a repeated long query that previously ranked
only one platform in the top twelve results. M9 preserves ranked documents
for scoring. M10 keeps one active Q8_0 inference, validates selected canonical
sources and exact quotes, maps valid local `E1` references to canonical IDs,
and caps confidence based on source count. An unsupported high demand level
after both model attempts yields an explicit abstention, never an invented
score. M11 decision rules were not changed.

The final single-worker Playwright session passed (`test-results/.last-run.json`)
using the exact pinned Qwen2.5-3B-Instruct Q8_0 tag and digest. Its ignored
machine-readable report is `output/step5/qwen3b-browser/results.json`.

| Real browser action | Time | Stored result |
| --- | ---: | --- |
| Validate after clarification | 265.106 s | Version 1; five numeric dimensions, demand abstained; 12 canonical documents from Hacker News and Stack Exchange; `INSUFFICIENT_EVIDENCE` |
| What-if scope change | 252.613 s | Same idea, version 2; five numeric dimensions; GitHub, Hacker News and Stack Exchange evidence; `INSUFFICIENT_EVIDENCE` |
| Niche Discover | 449.422 s | One new evaluated idea; six numeric dimensions; two platforms; `INSUFFICIENT_EVIDENCE` |

The browser displayed the persisted verdict/evidence, read history, and
compared the Validate and Discover ideas. Gateway logs for this session show
609 public run-status GETs and zero 503/connection-timeout entries. No GO
result was forced: the model's unsupported claims abstained or received a
low supported score, and M11 applied its configured gates. Earlier failed
runs and their causes remain in the ignored local reports and this record;
they are not counted as acceptance passes.

The final focused Step 5 regression passed (56 tests) and Ruff passed on
December 4. Nisar's scoring and orchestration work was committed by Nisar as
`84d1055` and published in PR #28, based on the existing PR #25 integration
branch. Mussa was requested for counterpart review. PR #28 hosted CI is still
running; no review or merge is claimed. PRs #25 and #27 remain open. Instructor
confirmation of the checkpoint's 3.09B actual parameter count and research
license remains pending. Step 6 has not begun.

## Historical 1.5B record (December 2, 2026)

The remainder of this record describes the earlier 1.5B work, including its
partial successes, failures and unverified acceptance gates. These are not
measurements of the 3B migration.

Updated 2026-12-02. Historical status: **implementation under local review; real model and
live application acceptance NOT VERIFIED**. This record supersedes the Step 4
capability inventory for Discover, Validate, verdict, what-if and scored history.
The Step 4 dark/light design and explicit synthetic previews remain available.

## Current Q8_0 local mode and acceptance

The 2026-12-02 final Step 5 prompt supersedes the earlier no-quantization rule
for **local inference only**. Native Windows Ollama 0.40.19 serves
`qwen2.5:1.5b-instruct-q8_0` to the small containerized M10 adapter over
`host.docker.internal:11434`. Ollama stays bound to Windows `127.0.0.1` and is
not published on a public interface. The installed GGUF reports family `qwen2`,
1,543,714,304 parameters, `Q8_0`, manifest digest
`b19683a34698365318287452c1711a7dd94253eba73c1f834e09a09c2b8d9415`,
and tag size 1,646,586,434 bytes. M10 verifies those properties and a real JSON
warm-up before readiness. The original downloaded BF16 checkpoint and its
optional Transformers adapter are unchanged; full BF16 inference remains
unverified and is not represented by Q8 results.

The shared WSL2 VM is now capped at **1536 MB**, with the previous `.wslconfig`
backed up at `C:\Users\User\.wslconfig.bak-20261202-step5`. Docker reported
1,469,632,512 usable bytes after restart. Twelve required app/data containers
became healthy under this cap; Step 2 duplicates, ingestion, and Minikube stayed
stopped. M3 `/ready` returned 200 with the exact Q8 identity after a real M10
warm-up. Two independent JSON probes succeeded beside the stack: initial 512
context, 9 generated tokens, 6.98 s elapsed and 5.51 s load; 2048 context,
9 generated tokens, 4.92 s elapsed and 3.77 s load. Evaluation rates were
19.3 and 22.2 tokens/s respectively. These are small probes, not a workflow
quality benchmark.

Live registration, login, profile creation/edit, and model-backed readiness
passed. Real Validate acceptance is still **NOT VERIFIED**: the first run
failed because six parallel dimensions exceeded an initial four-slot queue;
the second run showed several real `/score` completions but hit a 90 s queue
deadline and briefly timed out a profile poll under about 500 MB WSL swap use.
M10 now admits up to twelve queued/active dimension requests while still running
exactly one inference, and its bounded deadline is 220 s. The third real
Validate run completed: all six Q8 score requests, M9, M11 and M2 persistence
returned 200. All six scores abstained because the 12 retrieved real items were
from one unrelated platform; M11 correctly produced `INSUFFICIENT_EVIDENCE`.
The fourth run used a shorter deterministic retrieval query that selected real
GitHub, Hacker News and Stack Exchange records. M10 rejected two invalid model
answers per attempted score (HTTP 502), M9 returned 503 and M3 stored a failed
run. The strict boundary prevented unsupported citations/scores from reaching
M11. A one-time correction prompt now includes a safe rejection category, but
source-diverse scoring quality has **not** been re-verified.

During that work Windows free physical RAM fell to about 189 MiB, WSL swap use
reached about 534 MiB, local requests stalled, and the Docker API returned 500.
Docker Desktop and WSL were stopped after the completed evaluation was confirmed
in the named PostgreSQL volume; Ollama was unloaded without removing weights.
The 1536 MB WSL setting remains unchanged. The observed bottleneck is physical
host RAM and paging while Windows, Docker and Q8 weights coexist, rather than a
container reaching its per-service limit. Freeing at least roughly 1.3 GiB more
Windows RAM before starting the full stack would bring the observed low point
above 1.5 GiB; this is a **headroom target, not a verified capacity guarantee**.
Increasing the WSL cap alone would take more RAM from Windows. A 16 GB machine
or an appropriately provisioned private model host is the practical next test
environment if closing unused apps cannot provide that headroom.

No evidence-backed non-null score, source-diverse verdict, full browser journey,
or Step 5 sign-off is claimed. Sanitized local records are in ignored
`output/step5/live-acceptance*.json` and `validation-evaluation.json`.

## What exists

| Workstream | Implementation | Outstanding acceptance |
| --- | --- | --- |
| Mussa / M11 | Pure deterministic engine, ordered hard gates, goal weights, confidence, first-five floors, accepted objections, 14 sensitivity cases and bounded hypothetical projections | Counterpart review; real-model result validation |
| Mussa / M1/M2/UI | Authenticated public facade, immutable evaluation snapshots, additive migration `0002_step5_evaluations`, ownership checks, draft storage, actual run polling with transient retry, clarification/cancel, history, comparison and re-evaluation; real Postgres/Redis and storage/evidence browser checks passed | Full Q8 browser journey under stable memory |
| Nisar / M3 | Durable state machine in M2; two-run capacity; UUID idempotency; deadline/cancellation; real clarification restart and model-offline failure checks passed; completion/cancel race fixed | Real-model workflow recovery and end-to-end results |
| Nisar / M8 | Ideator → Gap Analyst → Skeptic; at most three rounds per candidate; exact evidence pain excerpt; reject unsupported objections; discard extractive safety failures | Real Q8 generation quality and context fit |
| Nisar / M9 | Four logical concurrent agents, six dimensions, computed features, bounded source-diverse quotations, validated score and gate provenance | Rubric calibration and quality with actual inference |
| Nisar / M10 | Native Ollama Q8_0 local adapter with verified identity and real warm-up, strict JSON/citation checks, one invalid-output retry, single inference worker and bounded queue; optional original BF16 loader preserved | Valid source-diverse scores, latency/RAM benchmark, optional BF16 baseline |
| Shared | Canonical Pydantic and browser response contracts, controlled-provider integration tests, optional CPU/CUDA dependency locks, Compose overlay and benchmark | Mussa/Nisar human reviews; published CI; live E2E |

One Codex session implemented both workstreams at Mussa's request. The current
Git identity is Mussa's authenticated identity; Nisar authorship/review is not
claimed. The user authorized publication of the Step 4/Step 5 branch work; the
separate uncommitted CSS change and prior memory note are excluded. The four Step 4
commits are published in [PR #24](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/pull/24).
The reviewed fixes and Step 5 work are committed in separate groups on
`codex/23-step5-workflows`, based on that Step 4 branch. The dependent PR, current
CI and remaining acceptance are tracked by [issue #23](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/issues/23).
Merge Step 4 first, then retarget the dependent PR to main. Actual counterpart
approval remains required; no approval or protected merge is fabricated. Existing
unrelated audit edits were preserved. User master/workflow/prompt Markdown is
ignored; production configuration, rubrics and handoff documentation are tracked.

## Original BF16 baseline and previous hardware blocker

Required model: **Qwen/Qwen2.5-1.5B-Instruct**, pinned revision
`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, 1,543,714,304 BF16 parameters.
Native BF16 weights alone occupy 3,087,428,608 bytes, approximately 2.88 GiB.
The optional BF16 adapter rejects quantized modules/configuration, different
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
check and have at least 4 GiB free VRAM. The BF16 adapter has no precision fallback;
the separate Ollama Q8 local mode above is now explicitly authorized.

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
On a 2026-12-02 follow-up, the user reaffirmed that only the original BF16
model is acceptable. Windows had about 0.65 GiB free RAM; the running Docker
containers used about 0.62 GiB combined within a 2 GB WSL ceiling. Container
limits are maximums, not reserved RAM. Even releasing the entire Docker VM
would leave well under the 5 GiB model-only safety threshold. Lowering the
global WSL ceiling further would also constrain the healthy database/API stack
and Ubuntu, so no additional cap change or application shutdown was made.
Optional locks are resolved and the CPU runtime imports successfully, but are
not yet validated by full-model inference.
Selected package versions: Torch 2.14.1, Transformers 5.25.0, Accelerate 1.16.0,
Safetensors 0.8.0 and psutil 7.2.2. CPU and Linux CUDA 12.6 locks are separate;
CUDA installation is intentionally opt-in. Compatibility of the complete runtime
remains subject to the actual model benchmark.

The user's earlier Docker resource request applied a 2 GB
WSL VM cap, four CPUs, 1 GB swap and automatic cache reclamation, plus a final
`docker-compose.laptop.yml` overlay. Eleven application/data containers are
healthy; real browser storage/evidence and PostgreSQL/Redis checks passed. See
[the current laptop startup commands](SETUP_GUIDE.md#8-gb-laptop-bounded-dockerwsl-profile).
That earlier 2 GB profile is superseded by the 1536 MB Q8 local mode above.
Neither model's weights are loaded inside the Docker VM.

Upstream references: [original checkpoint](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct),
[Qwen2 Transformers implementation](https://huggingface.co/docs/transformers/model_doc/qwen2),
[official PyTorch installation variants](https://pytorch.org/get-started/previous-versions/).

## Local and private-host execution

Normal development/CI continues using `requirements.lock.txt` and
`requirements-dev.lock.txt`; those files do not install model packages or weights.
The default Step 2 mock paths remain explicitly mock. Step 5 requires
`WORKFLOW_MODE=step5` and the real M10 service; the local default is
`SCORER_MODE=ollama`, while `SCORER_MODE=base` selects optional BF16 on a larger
host. Hosted substitution, paid search and training remain disabled. Local Q8_0
inference is explicitly enabled by the latest prompt.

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

For the optional BF16 baseline, launch a single M10 process on an adequately
provisioned private host after a successful model-only benchmark. For example:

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
For the tested Windows Ollama mode, use the 1536 MB startup commands in
[SETUP_GUIDE.md](SETUP_GUIDE.md#8-gb-laptop-bounded-dockerwsl-profile). The
following earlier command illustrates the optional private BF16-host topology:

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

1. Complete repeatable Q8_0 benchmark measurements for the full application:
   peak Windows RAM, Ollama process memory, Docker VM/container memory, latency,
   tokens/s, JSON validity and supported citations. Small probe timings above
   do not establish real workflow quality. Preserve the BF16 cache for later
   baseline work; its full inference remains optional and unverified.
2. Resolve any live model timeout, JSON/schema, citation or resource failures
   found under the fixed 1536 MB WSL cap. Do not increase the cap silently.
3. Run real Discover, Validate, clarification, insufficient-evidence, failure,
   history/compare and what-if browser journeys using actual M6 and M10. Check
   context fit, valid JSON rate, evidence support, latency and gate quality.
4. Real PostgreSQL/Redis checks, capped Compose startup, clarification restart,
   model-offline failure and six application-image critical scans passed in
   earlier controlled runs. Recheck image, unit, frontend and real-model gates
   after these Q8 changes; fixtures do not substitute for live acceptance.
5. Obtain actual counterpart review, publish only when authorized, run CI, and
   merge through protected PRs. No reciprocal review has been fabricated.

LoRA/fine-tuning, full M12 semantic criticism/guardrails, M13 telemetry/costs,
paid/deep collection, budget approvals and deployment remain Step 6 or later.

## Step 6 handoff (not implemented)

- Collect at least 300 idea/evidence/dimension examples covering all six rubrics
  and score levels; authorized hosted labeling must have explicit budget/egress.
- Both members manually check at least 60 examples. Split by idea to prevent
  leakage; keep the official verdict threshold tuning set separate from training.
- Keep the original BF16 base unchanged; decide the Step 6 training precision
  separately before fine-tuning. Record dataset hashes, split IDs, hyperparameters, package versions,
  actual GPU/dtypes, resource use and adapter/checkpoint provenance outside Git.
- Compare base, fine-tuned and authorized hosted outputs on held-out hand-checked
  cases: MAE, within-one-point rate, valid JSON, supported citations, latency,
  cost and an explained failure. Current adapter/model has no fine-tuned claim.
- If native BF16/LoRA does not fit the allocated Kaggle accelerator, report that
  blocker or use suitable hardware. Do not change precision to manufacture success.

Proposed human-review groups: “Add deterministic verdict rules and shared
evaluation contracts”; “Connect evidence-backed agents to local Q8 Qwen”;
“Persist owned evaluations and expose workflow actions”; “Connect the research
workspace to stored verdicts and versioned what-if results”. These are proposed
review titles, not existing commits/PRs or fabricated teammate contributions.
