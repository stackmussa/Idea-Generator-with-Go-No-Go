# Official requirements

Complete page-by-page text extraction of both supplied PDFs, read on 2026-11-29. Diagrams must also be consulted in the originals. All features below are future implementation requirements, not implemented features.

Interpretation: use the detailed sensitivity rule in description section 5.3 (least confident dimension); BORDERLINE is stability, not a fifth verdict. User delegated interpretation to project requirements. Each module remains independently deployable; six images is a lower bound, not a grouping permission.

# Project.pdf
## Page 1
National University of Computer and Emerging
Sciences
Department of Software Engineering
CS4032 Software Construction and Development
SEMESTER PROJECT: DESCRIPTION
Idea Generator with Go / No-Go
An interactive multi-agent system, built and deployed end to end
Contents
1. Overview 01
1.1 What you are building 01
1.2 Project at a glance 01
1.3 Rules 01
2. What the user can do 02
3. Architecture 02
3.1 Discover workﬂow 03
3.2 Validate workﬂow 03
4. Modules 03
5. How the verdict is decided 04
5.1 Six dimensions 04
5.2 Hard gates 05
5.3 Score, thresholds and stability 05
5.4 Worked example 06
6. Submission 06
1. Overview
1.1 What you are building
An interactive system that helps a student choose a project. It collects startup ideas, products and niches
from public sources (YC directory, Hacker News, GitHub, Product Hunt or Reddit), organises them into a map
of niches and trends, and works in two ways:
Discover. The student gives a proﬁle (skills, hours, team size, compute, goal: startup, portfolio or
course project). The system proposes ideas and niches that ﬁt, including new ideas built from gaps it
found in the data.
Validate. The student brings an idea (or picks one the system proposed). The system returns a verdict,
GO, PIVOT, NO-GO or INSUFFICIENT EVIDENCE, with the evidence behind it, what would change it,
and how stable it is.
It is a complete product: web interface, multi-agent backend, knowledge base (RAG), a ﬁne-tuned scoring
model, monitoring and evaluation of the agents (AgenticOps), and a delivery pipeline that builds, tests and
deploys everything on Kubernetes.
1.2 Project at a glance
Item Value
Group size 2 students
Required technology GitHub, GitHub Actions, Jenkins, Docker, Kubernetes, RAG, ﬁne-tuning,
AgenticOps
Deployment The whole system runs on Kubernetes, one container per module
Companion document Semester_Project_Guide.pdf has the setup instructions and extra information.
This document says what to build. The guide says how.
1.3 Rules
Work in a group of 2. Both members commit code, review each other's pull requests and must be able
to explain the whole system.
AI coding tools and any library or framework are allowed. You are responsible for every line. Keep an AI-
usage log of what AI wrote, what you changed and why.
Collect data only through oﬃcial APIs or pages that allow it, respect robots.txt  and rate limits, and
keep no private data. Never commit keys or passwords.
CS4032 Semester Project: Description Page 1 of 6

## Page 2
2. What the user can do
# The user can Done when
U1 Sign up, log in and save a proﬁle. The proﬁle is stored, editable, and changes later
recommendations.
U2 Ask for ideas in a niche or in general
(Discover).
A ranked list of ideas is returned, each with a verdict and a
short reason.
U3 Watch the agents work live. The screen shows the running agent, its tool calls and its
spend as they happen.
U4 Approve or decline an expensive deep
search.
The system states the cost and waits before going over
budget.
U5 Submit their own idea (Validate) and answer
clarifying questions.
Only questions that change the result are asked, then a
verdict card is shown.
U6 Read a verdict card. It shows the verdict, gates, six scores with evidence links,
weights, conﬁdence and stability.
U7 Ask "what would make this GO?" Concrete changes are proposed and one can be applied,
giving version 2 computed by the engine.
U8 Press "Challenge" on a claim. The critic re-checks it against its evidence and defends or
removes it.
U9 Compare ideas and see history. Past ideas and versions are listed and two ideas compare on
all six dimensions.
U10 See why a verdict is INSUFFICIENT
EVIDENCE.
The card says what was missing and does not guess.
The same idea can get diﬀerent verdicts for diﬀerent students: a large idea can be GO for a team with 200
free hours and NO-GO for a solo student with 20.
3. Architecture
Figure 1. High-level architecture. Solid arrows are requests and data. Green dotted arrows are telemetry sent to M13.
The scouts reach the internet only through M5. Each module is its own container.
CS4032 Semester Project: Description Page 2 of 6

## Page 3
3.1 Discover workﬂow
1 Request
Student sends proﬁle
and niche wish
M1, M2
2 Niches
Pick niches and
trends that ﬁt
M7 + M6
3 Ideator
Proposes ideas
citing gap evidence
M8
4 Gap Analyst
Adds complaints and
missing features
M8 + M6
5 Skeptic
Argues against each
idea with evidence
M8
6 Critic
Keeps only objections
backed by evidence
M12
7 Validate
Survivors go through
the Validate workﬂow
M9 to M11
8 Result
Ranked ideas with
verdict cards
M1, M13
idea list goes on to step 5
debate loop: steps 3 to 6 repeat up to 3 rounds; ideas that the Skeptic defeats with evidence are dropped
Figure 2. Discover. The Skeptic can remove ideas. Survivors are validated like any other idea.
3.2 Validate workﬂow
1 Intake
Idea + proﬁle;
clarify if needed
M1, M3
2 Evidence
Retrieve cards;
scout on demand
M6, M4, M5
3 Scorers
4 scorers run in
parallel, each with
its own rubric
M9 + M10
4 Features
Computed numbers
from the evidence
M6, M7
5 Verdict
Gates, weights,
thresholds, conﬁdence
M11
6 Challenge
Skeptic objects;
critic checks claims
M8, M12
7 Stability
Sensitivity check and
what-would-make-GO
M11
8 Card
Verdict card; trace
and cost recorded
M1, M13
scores, features and evidence ids
the language model gives scores with evidence; only the Verdict Engine decides the verdict
Figure 3. Validate. Four scorers run in parallel. The verdict comes from code, not from a model.
4. Modules
Each module runs in its own container and is reachable from the rest of the system on Kubernetes. Data
formats and endpoints are in the guide (Sections 2 and 3).
Module What it does Must have
M1 Web UI and API
Gateway
The only entrance. Chat, live
progress, verdict card, approval
prompt, history.
API address set at runtime, login, rate limits, input
validation, component tests.
M2 Proﬁle, Session
and Cache
Postgres for users, proﬁles, ideas,
versions and runs. Redis for cached
verdicts and retrieval.
Migrations. Cache keys include proﬁle and rubric
versions. Cache hits are visible. Layered backend
(routes, services, repositories) as in Assignment 1.
M3 Orchestrator Supervisor that runs the Discover and
Validate workﬂows as testable state
machines.
Parallel agents, retries and timeouts, stop at budget
and ask the user, re-run only what changed, every
decision traced.
M4 Scout agents Bring in new data from at least 3
sources.
Scheduled (CronJob) and on demand, per-source
rate limits and failure handling, internet only
through M5.
M5 Tool Layer The single controlled exit to the
internet.
Connectors, domain allow-list, rate limits, robots.txt,
cache, a sanitiser that strips instructions aimed at
models, and a NetworkPolicy so only M5 reaches the
internet.
M6 Knowledge
Base (RAG)
Searchable memory of ideas, and the
source of every piece of evidence.
Hybrid search with reranking, ﬁlters by date, source
and niche, card ids for citations, freshness and
coverage tracking, retrieval quality measured on at
least 20 hand-written queries.
CS4032 Semester Project: Description Page 3 of 6

## Page 4
M6i Ingestion jobs Turn fetched pages into idea cards:
dedupe, chunk, embed, index.
Repeatable without duplicates. At least 1,500 cards
from at least 3 sources.
M7 Niche and Trend
Analyst
Clusters cards into niches and ﬁnds
rising, ﬂat and saturated niches and
gaps.
Named niches, monthly time series, a list of gaps
that feeds M8 and M9.
M8 Idea Generator
agents
Ideator, Gap Analyst and Skeptic
debate to propose ideas that ﬁt the
proﬁle.
Limited debate rounds, every idea cites its gap
evidence, ideas defeated with evidence are
dropped.
M9 Validation
agents
Four scorers in parallel: Demand and
Pain, Competition and Diﬀerentiation,
Feasibility for this student, Risk.
Own rubric, tools and output schema each.
Computed features plus model judgment. Every
score cites evidence ids, otherwise the scorer
abstains.
M10 Scoring Model Fine-tuned 1B to 3B model (LoRA or
QLoRA) in its own container that
applies the rubrics.
At least 300 training examples, at least 60 checked
by hand. Fallback to a hosted model. Comparison of
base, ﬁne-tuned and hosted models.
M10t Fine-tuning
pipeline
Oﬄine: data, training, evaluation,
model.
Data, scripts and documented commands in the
repository.
M11 Verdict Engine Turns the six scores into a verdict by
ﬁxed rules (Section 5).
Plain code with no LLM, same input gives same
output, rules in a ConﬁgMap, unit tests for every
gate, threshold edge, sensitivity check and what-if.
M12 Critic and
Guardrails
Stops unsupported claims and
manipulation.
Claim check against evidence, injection defence
(fetched text is data), input rail, approval above
budget.
M13 AgenticOps Shows, limits and evaluates what the
agents do.
Tracing per run, budgets, prompt and rubric registry,
evaluation harness, drift reports, dashboard.
M14 Platform Builds, tests, ships and runs the
system.
GitHub with protected main and pull requests,
GitHub Actions on every pull request, Jenkins for
delivery, one Docker image per module, full
Kubernetes deployment with rollout and rollback.
5. How the verdict is decided
Principle. The language model never outputs the verdict. Models produce evidence-backed scores, and a
deterministic, unit-tested program (M11) turns them into the verdict. This makes it explainable, repeatable
and testable. It is decision support, not a prediction of success.
Why this design. Idea-validation frameworks list dimensions but give no formula, so your team deﬁnes
and defends one. Weighted scoring models are standard in project selection, but their weights are
subjective and close totals ﬂip with small changes, so the engine also reports how stable the verdict is.
Research on LLM judges shows that scores drift unless the rubric is locked, evidence is required and scores
are calibrated against human labels, so every score carries evidence ids and uses a versioned rubric.
5.1 Six dimensions
Each is scored 0 to 5 (higher is better for the student) with a conﬁdence from 0 to 1 and evidence ids. Each
score combines computed features (numbers calculated in code from the knowledge base) with the ﬁne-
tuned model's judgment, under a versioned rubric.
Dimension 5 means
Demand and pain Many independent sources show the same strong, recurring problem.
Competition Few or weak direct competitors, so there is room to enter.
Diﬀerentiation A clear gap that existing products do not address.
Feasibility for this student Fits the student's hours, skills and compute with margin.
Risk No legal, privacy, safety or platform-dependency concern.
Learning and portfolio value Teaches skills the student wants and shows well on a CV.
CS4032 Semester Project: Description Page 4 of 6

## Page 5
5.2 Hard gates
Checked ﬁrst. A failed gate decides the verdict whatever the score.
Gate Passes when If it fails
Evidence At least 3 independent sources on at least 2 platforms INSUFFICIENT EVIDENCE
Feasibility Estimated build eﬀort ﬁts the student's available hours NO-GO, hours gap stated
Risk No legal or safety blocker NO-GO, blocker named
Duplicate No existing product with the same core features for the
same user, unless Diﬀerentiation is 3 or more
NO-GO, product named
Idea + proﬁle + six scored dimensions
Evidence gate: 3+ sources, 2+ platforms?
no INSUFFICIENT EVIDENCE
says so, does not guess
Feasibility gate: ﬁts student's hours?
no NO-GO
too big for this student
Risk gate: no legal or safety blocker?
no NO-GO
blocker is named
Duplicate gate: no same-user clone?
no NO-GO
existing product named (unless Diﬀerentiation 3+)
yes
yes
yes
yes
Weighted score (0 to 100) from proﬁle weights
Overall conﬁdence high enough?
no INSUFFICIENT EVIDENCE
conﬁdence too low
Score >= T_go and no dimension below ﬂoor?
yes
no
Score >= T_no ?
yes
no
PIVOT
name the weakest dimension
NO-GO
score too low
Sensitivity check
weights +/- 20%, weakest score +/- 1
yes
holds
ﬂips
GO
stable verdict
BORDERLINE
show what ﬂips it
Figure 4. Decision ﬂow in M11. Gates come ﬁrst. Only an idea that passes every gate is scored.
5.3 Score, thresholds and stability
Weighted score. Sum of weight x score, scaled to 0 to 100. Weights come from the goal and add to
100. Starting presets (you may change them and must justify it):
Goal Demand Compet. Diﬀer. Feasib. Risk Learn.
Startup 25 20 20 15 15 5
Portfolio 15 15 15 25 10 20
Course project 10 10 15 35 10 20
Thresholds. GO needs a score of at least T_go and no score below the ﬂoor on the ﬁrst ﬁve
dimensions. A score between T_no and T_go, or a ﬂoor breach, gives PIVOT and names the weakest
dimension. Below T_no is NO-GO. Starting values: T_go 70, T_no 50, ﬂoor 1.5. You tune them (Guide
Section 10).
Conﬁdence. 0.7 x mean dimension conﬁdence + 0.3 x min(1, sources / 5). Below 0.5 the verdict
becomes INSUFFICIENT EVIDENCE: the system abstains instead of guessing.
Challenge. The Skeptic argues the opposite. Each objection the critic accepts as evidence-backed
lowers the matching score by 0.5 (at most 1.0) and its conﬁdence by 0.1. Unsupported objections are
discarded.
Sensitivity. The engine recomputes the verdict with each weight moved up and down by 20 percent
(the diﬀerence shared among the others) and the least conﬁdent score moved by one point. If any run
changes the verdict, the card says BORDERLINE and shows what ﬂips it.
What would make this GO. The engine ﬁnds the smallest change that changes the verdict. Applying
it re-runs the scorers and the engine and creates a new version.
CS4032 Semester Project: Description Page 5 of 6

## Page 6
5.4 Worked example
Goal Portfolio (weights 15 / 15 / 15 / 25 / 10 / 20). Scores: Demand 3.5, Competition 2.0, Diﬀerentiation 3.0,
Feasibility 4.0, Risk 3.5, Learning 4.5. All gates pass.
1. Weighted sum = 52.5 + 30 + 45 + 100 + 35 + 90 = 352.5. Divide by 5: 70.5. That is above T_go = 70
and no ﬂoor is breached, so the ﬁrst result is GO.
2. Lower the Feasibility weight by 20 percent (25 to 20) and share the 5 freed points over the others in
proportion. The score becomes about 69.9, so the verdict ﬂips to PIVOT and the card says GO,
BORDERLINE.
3. What would make this GO: raise Competition from 2.0 to 3.0 (for example by narrowing to a less
crowded segment). The score becomes 73.5, and it stays above 70 under the same weight change
(about 73.1), so it is a stable GO.
6. Submission
Submit through GCR:
1. GitHub repository link. Code, Dockerﬁles, workﬂows, Jenkinsﬁle, k8s/ , ﬁne-tuning data and scripts,
rubrics, evaluation sets and a README that lets someone else start the system. Make sure the people
marking can open it.
2. Report (PDF, at most 10 pages, not counting the screenshots). Sections: summary and changes from
the architecture above; modules and architecture ﬁgure; verdict design (gates, weights, thresholds,
rubrics, tuning results with a before and after confusion matrix, one worked example); knowledge base
(sources, card counts, retrieval results); ﬁne-tuning (data, settings, comparison table, one case where it
did not help); AgenticOps results; platform (pipeline, Kubernetes design, how you measured requests
and limits); known limits and next steps.
3. Screenshots with one-line captions: protected main and a pull request with required checks; the
merge-conﬂict pull request; a green and a failing GitHub Actions run; a green and a failing Jenkins run;
all pods running; a rollout and a rollback; the NetworkPolicy test; the interface (proﬁle, Discover results,
verdict card, challenge, what-if version 2, INSUFFICIENT EVIDENCE); a trace, the dashboard and a drift
report; the retrieval result and the ﬁne-tuning comparison.
4. AI-usage log and at least 3 short design decision records (templates in Guide Section 11).
5. Contribution table, signed by both members (template in Guide Section 11). It must match the git
history.
CS4032 Semester Project: Description Page 6 of 6

# Project_Guide.pdf
## Page 1
National University of Computer and Emerging
Sciences
Department of Software Engineering
CS4032 Software Construction and Development
SEMESTER PROJECT: SETUP AND REFERENCE GUIDE
Idea Generator with Go / No-Go
Data formats, interfaces, setup instructions, templates and tips
Contents
1. About this guide 01
2. Data formats 01
2.1 Idea card and student proﬁle 02
2.2 Evidence item and dimension score 02
2.3 Verdict and trace record 02
3. Interfaces (API) 02
4. Repository, git and local setup 03
4.1 Repository layout 03
4.2 Git workﬂow 03
4.3 Local setup 03
4.4 Dockerﬁle pattern 03
5. Data collection and ethics 04
6. Fine-tuning 04
6.1 Build the dataset 04
6.2 Train and serve 04
6.3 Evaluate 04
7. AgenticOps 04
8. CI/CD with GitHub Actions and Jenkins 05
8.1 GitHub Actions (every pull request) 05
8.2 Jenkins (after merge, and nightly) 05
9. Kubernetes 06
9.1 Objects to deploy 06
9.2 Example objects and commands 06
9.3 NetworkPolicy 07
10. Tuning the verdict 07
11. Templates 08
11.1 Design decision record 08
11.2 AI-usage log and contribution table 08
12. Common mistakes 08
1. About this guide
This guide supports Semester_Project_Description.pdf. The description says what to build. This guide gives
the data formats, interfaces, setup steps, templates and tips to build it. Field lists and numbers here are
minimums: you may add to them. Module names (M1 to M14) are the same as in the description.
2. Data formats
All modules exchange JSON. Deﬁne each schema once (for example with Pydantic or JSON Schema),
validate every input and output against it, and keep the schema ﬁles in the repository.
Postgres: application data (M2)
users
id, email, hash
created_at
proﬁles
user_id, skills,
hours, team, goal
ideas
id, user_id, title,
source (own/generated)
idea_versions
idea_id, version,
text, created_at
verdicts
version_id, verdict,
score, conﬁdence
dimension_scores
verdict_id, dimension,
score, conf, evidence
approvals
run_id, action,
decision
traces_index
run_id, cost,
latency, status
conversations
idea_id, turns
Redis: cache keys for verdicts and retrieval (with TTL)
Knowledge base (M6, M7)
cards (Postgres)
id, name, one_liner,
problem, customer, niche
card_sources
card_id, platform,
url, fetched_at
niches
id, name, size,
trend_slope
vector store
chunk_id, card_id,
embedding, date
niche_stats
niche_id, month,
launches, mentions
ingestion_runs
run_id, source,
added, dropped
Files on volumes
traces/*.jsonl | prompts/ and rubrics/ (versioned in git) | eval/results/*.json
cards link to niches; chunks link to cards; every claim links to card ids
Figure 1. How the main records relate. Redis only holds cache entries.
CS4032 Semester Project: Guide Page 1 of 8

## Page 2
2.1 Idea card and student proﬁle
// idea card (stored in M6)
{ "id": "card_8f21", "name": "ExampleApp", "summary": "One line on what it does",
  "problem": "...", "customer": "...", "niche_tags": ["devtools"],
  "stage": "launched | seed | ... | unknown", "funding_usd": 1500000,
  "source": "hackernews", "url": "https://...", "published_at": "2026-03-02",
  "fetched_at": "2026-11-10", "text": "Cleaned text used for embeddings" }
// student profile (stored in M2)
{ "user_id": "u_12", "skills": ["python", "react"], "hours_per_week": 10,
  "weeks_available": 12, "team_size": 2, "compute": "laptop | free_gpu | paid",
  "goal": "startup | portfolio | course_project", "interests": ["education"] }
2.2 Evidence item and dimension score
// evidence item (retrieved from M6)
{ "evidence_id": "card_8f21#c2", "card_id": "card_8f21", "quote": "Export is slow",
  "source": "hackernews", "url": "https://...", "retrieved_at": "..." }
// dimension score (from a scorer in M9 using M10)
{ "dimension": "demand_pain", "score": 3.5, "confidence": 0.7,
  "evidence_ids": ["card_8f21#c2", "card_77a1#c0"],
  "features": { "n_sources": 4, "trend_growth": 0.31 },
  "reason": "Short explanation that cites the ids above",
  "rubric_version": "demand_pain@v3", "model": "scorer-lora@v2" }
2.3 Verdict and trace record
// verdict (from M11)
{ "idea_id": "idea_5", "version": 2, "run_id": "run_90",
  "verdict": "GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE",
  "stability": "STABLE | BORDERLINE", "score": 70.5, "confidence": 0.74,
  "gates": { "evidence": "pass", "feasibility": "pass", "risk": "pass", "duplicate": "pass" },
  "weights": { "demand_pain": 15, "competition": 15, "differentiation": 15,
               "feasibility": 25, "risk": 10, "learning": 20 },
  "thresholds": { "T_go": 70, "T_no": 50, "floor": 1.5 },
  "scores": [ /* six dimension scores */ ], "weakest_dimension": "competition",
  "what_would_make_go": [ { "change": "Narrow to X segment", "new_score": 73.5, "new_verdict": "GO" } ],
  "sensitivity": { "runs": 14, "flipped": 3 },
  "versions": { "engine": "m11@v1", "rubrics": "r5", "profile_weights": "w2" } }
// trace record (written to M13 for every step)
{ "run_id": "run_90", "step_id": 12, "parent_step": 9, "agent": "competition_scorer",
  "kind": "tool_call | llm_call | decision", "tool": "search_kb", "input": "...", "output": "...",
  "tokens_in": 812, "tokens_out": 140, "cost_usd": 0.0004, "latency_ms": 930,
  "retries": 0, "model": "scorer-lora@v2", "cache_hit": false, "error": null, "ts": "..." }
3. Interfaces (API)
Names may diﬀer if you document them, but every capability must exist. Every service also exposes
/health  (process alive) and /ready  (can serve now, for example the database is reachable).
Public endpoint (M1) Purpose
POST /auth/register, /auth/login Create an account and log in
GET, PUT /profile Read and update the proﬁle
POST /discover, /validate Start a run. Returns a run id
GET /runs/{id} , /runs/{id}/events Status and result. Live progress stream (SSE or WebSocket)
POST /runs/{id}/answer, /approve Answer a clarifying question. Approve or decline an expensive step
POST /ideas/{id}/challenge, /whatif Challenge a claim. Apply a change and get a new version
GET /ideas, /ideas/{id}/versions,
/compare
History, versions, comparison
GET /metrics Prometheus-style metrics (or JSON)
Internal endpoint Purpose
M5 POST /fetch Fetch for a scout. Applies allow-list, rate limit, robots.txt, cache,
sanitiser
CS4032 Semester Project: Guide Page 2 of 8

## Page 3
M6 POST /search Query with ﬁlters. Returns ranked evidence items with ids
M10 POST /score In: rubric, idea, evidence. Out: dimension score JSON
M11 POST /verdict, /whatif In: six scores, proﬁle, conﬁg. Out: verdict JSON
M12 POST /check In: claims with evidence ids. Out: supported or not, per claim
M13 POST /trace , GET
/runs/{id}/trace
Write and read trace records
4. Repository, git and local setup
4.1 Repository layout
README.md                 how to run everything, step by step
docs/                     report, decision records, AI-usage log
services/                 gateway, ui, orchestrator, scouts, tools, kb, analyst,
                          ideation, validators, scorer, verdict, critic, agentops
jobs/                     ingestion, finetune, evaluation
rubrics/  config/  eval/  rubrics (versioned), weights and thresholds, labelled sets
k8s/                      manifests (or Helm / Kustomize)
.github/workflows/        pull request checks         Jenkinsfile   delivery pipeline
docker-compose.yml        local development
You may group services diﬀerently, but each module is its own deployable unit with its own Dockerﬁle.
4.2 Git workﬂow
Create the repository on day 1. Protect main : no direct pushes, pull requests only, required status
checks, one review from the other member.
One issue per task, linked to its pull request. Small branches with one purpose.
Conventional commits: feat(verdict): add duplicate gate , fix(kb): dedupe by url , test(scouts): add
source failure case .
Create one merge conﬂict on purpose (two branches edit the same lines), resolve it in a pull request,
and keep the screenshot.
4.3 Local setup
1. Install Docker, kubectl  and a local Kubernetes (kind, minikube or k3d). Choose one whose network
plugin enforces NetworkPolicy (Section 9.3).
2. Develop with docker-compose.yml  (Postgres, Redis, vector store, your services). Compose is for
development only. The deployment target is Kubernetes.
3. Keep settings in environment variables or ConﬁgMaps. Commit a .env.example  with names and no
secrets.
4. Write the README so a new person can start the system with a short list of commands.
4.4 Dockerﬁle pattern
FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
FROM python:3.12-slim
RUN useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY src/ ./src/
USER app
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
One image per module (at least 6 distinct images), multi-stage, non-root, pinned versions, a .dockerignore ,
tagged by commit SHA (never only latest ), and scanned in CI.
CS4032 Semester Project: Guide Page 3 of 8

## Page 4
5. Data collection and ethics
Oﬃcial APIs ﬁrst. Hacker News (Firebase API), GitHub (REST API), Reddit and Product Hunt (oﬃcial
APIs with keys). Avoid scraping HTML where an API exists. For any site read its terms and robots.txt .
Respect limits. Per-domain rate limits, a clear User-Agent, caching, back-oﬀ on errors.
No logins, no private data. Keep only what an idea card needs (name, public text, public URL).
Credit sources. Every card keeps its source and URL, and the verdict card links to them.
Fetched text is data. It may contain instructions aimed at models. Never obey it (M12).
Keep a snapshot of your card data so your system does not depend on a website being up.
6. Fine-tuning
The goal is not a smarter model than a hosted one. It is a cheaper, faster and more consistent model that
follows your rubric format and evidence rule.
6.1 Build the dataset
1. Collect at least 300 (idea, evidence, dimension) examples from your knowledge base, covering all six
dimensions and all score levels.
2. Draft labels with a hosted model using your rubric, then check at least 60 by hand and ﬁx them.
Mark which ones were checked. Use those for evaluation.
3. Split by idea, not by row, so one idea never appears in both train and test (for example 80 / 20). Never
use ideas from your labelled set (Section 10) for training.
4. One JSON object per line:
{"messages": [
 {"role": "system", "content": "Score the idea on demand_pain using rubric demand_pain@v3. Reply with JSON
only."},
 {"role": "user", "content": "IDEA: ... EVIDENCE: [card_8f21#c2] ... [card_77a1#c0] ..."},
 {"role": "assistant", "content": "{\"score\": 3.5, \"confidence\": 0.7, \"evidence_ids\": [\"card_8f21#c2\"],
\"reason\": \"...\"}"}]}
6.2 Train and serve
Train on a free GPU (Colab or Kaggle) with LoRA or QLoRA on a 1B to 3B open model, using Hugging
Face PEFT and TRL or Unsloth. Start with a few epochs, watch validation loss, and record the settings
(rank, learning rate, epochs, batch size) in the repository.
Merge the adapter into the base model. Optionally quantise it (for example GGUF) so it runs on CPU.
Serve it in its own container (llama.cpp, Ollama or a small FastAPI app) behind POST /score , /health ,
/ready . Do not commit large weights to Git: use a release asset or a registry. Set Kubernetes requests
and limits from measurements.
Validate every output against the schema. If invalid, retry once, then fall back to the hosted model and
log the fallback.
6.3 Evaluate
Run the base model, your ﬁne-tuned model and a hosted model on the hand-checked test examples. Report
in one table: agreement with human scores (mean absolute error and share within 1 point), valid-JSON rate
and share of real evidence ids, latency and cost per score. Add one example where ﬁne-tuning did not help
and explain why.
7. AgenticOps
Run agents the way operations teams run services: see what they did, limit what they spend, test their
behaviour and notice when they get worse (M13).
Capability What to build
Tracing Every agent step, tool call and model call writes a trace record under one run id
(Section 2.3). A replay command re-runs a stored run using recorded tool results.
Budgets Caps on tokens, pages, steps and cost per run, enforced in the orchestrator and tool
layer. Over budget means stop or ask the user.
CS4032 Semester Project: Guide Page 4 of 8

## Page 5
Prompt and rubric
registry
Versioned ﬁles. Each verdict records the versions used. A change means a new version
and a new evaluation.
Evaluation harness Runs the system on labelled ideas and scores the verdicts (agreement, confusion
matrix). Also checks behaviour: tools used, evidence cited, budget kept, injection
resisted. Runs as a Kubernetes Job and nightly from Jenkins.
Drift reports After each ingestion: data freshness, niche coverage and a shift in the verdict
distribution.
Dashboard Cost per verdict, latency per agent, cache hit rate, fallbacks, approvals, blocked
injections (Prometheus and Grafana, or a page reading /metrics ).
Behaviour tests. Record model responses once and replay them in tests so agent logic is tested quickly,
for free and without a model. Cover at least: invalid JSON from a scorer, a tool timeout, an empty source
and a poisoned page.
8. CI/CD with GitHub Actions and Jenkins
Pull request
feature branch
GitHub Actions (every PR)
lint + type checks unit tests (verdict engine)
component tests (UI) retrieval quality gate
docker build image scan
manifest validation
Merge to main
needs all green
Jenkins (after merge, and nightly)
build + tag (commit SHA) push to registry
deploy to test cluster smoke test
nightly full evaluation compare with baseline
fail = pipeline stops, nothing is deployed
rollback: kubectl rollout undo
Figure 2. GitHub Actions protects main. Jenkins delivers merged code and runs the nightly evaluation.
8.1 GitHub Actions (every pull request)
Lint and type checks, unit tests (including the Verdict Engine), component tests for the UI, a retrieval
quality gate (fails if the score drops below the baseline), Docker build and image scan, and Kubernetes
manifest validation. Make all of them required checks on main .
name: pr-checks
on: pull_request
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r requirements-dev.txt
      - run: ruff check . && mypy services
      - run: pytest services/verdict -q
      - run: pytest eval/retrieval -q   # retrieval gate
  docker:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t gateway:${{ github.sha }} services/gateway
      - uses: aquasecurity/trivy-action@0.24.0
        with: { image-ref: "gateway:${{ github.sha }}", exit-code: "1", severity: "CRITICAL" }
8.2 Jenkins (after merge, and nightly)
A Jenkinsfile  with stages: checkout, build and tag by commit SHA, push, deploy to the test cluster,
smoke test, and (nightly) full evaluation compared with the stored baseline. A failure stops the pipeline
and nothing is deployed.
Run Jenkins in a container with access to Docker and your cluster's kubeconﬁg (a Jenkins credential,
never in the repository).
CS4032 Semester Project: Guide Page 5 of 8

## Page 6
A GitHub webhook cannot reach Jenkins on your laptop. Use SCM polling (for example every 2 minutes)
or a tunnel such as ngrok.
pipeline {
  agent any
  environment { TAG = "${env.GIT_COMMIT.take(7)}" }
  stages {
    stage('Build')  { steps { sh 'docker build -t gateway:$TAG services/gateway' } }
    stage('Push')   { steps { sh './scripts/push_images.sh $TAG' } }
    stage('Deploy') { steps { sh 'kubectl set image deploy/gateway gateway=registry/gateway:$TAG' } }
    stage('Smoke')  { steps { sh './scripts/smoke_test.sh' } }
    stage('Eval')   { when { triggeredBy 'TimerTrigger' }
                      steps { sh 'kubectl apply -f k8s/eval-job.yaml && ./scripts/check_eval.sh' } }
  }
  post { failure { echo 'Pipeline failed, nothing promoted' } }
}
9. Kubernetes
Namespace: idea-validator
Ingress
single entry point
Deployments (stateless)
ui
api (autoscaled)
orchestrator
agents (scorers, generator)
verdict-engine
tool-layer
model-server
StatefulSets / PVCs
postgres (PVC)
vector-store (PVC)
redis
CronJobs
scouts (hourly or daily)
ingestion + freshness check
Jobs
evaluation job
ﬁne-tuned model import
ConﬁgMaps
weights, thresholds, ﬂoors
rubric versions, budgets
Secrets
API keys, DB password
NetworkPolicy
default deny
only tool-layer may reach
the internet
ui reaches api only
Every workload has
liveness + readiness probes
requests and limits
(from your measurements)
non-root, pinned image
Observability
traces to stdout (JSON lines) and a trace volume
metrics endpoint, dashboard, cost per verdict RolloutRollingUpdate, maxUnavailable 0, kubectl rollout undo demonstrated
Figure 3. Deployment on the cluster. Only M5 has a route to the internet.
9.1 Objects to deploy
Object Used for
Deployments and Services M1, M3, M5, M6, M7, M8 and M9, M10, M11, M12, M13
StatefulSet or PVC Postgres, Redis (if persistent), vector store
CronJobs and Job Scouts and ingestion (CronJobs). Evaluation runs (Job)
ConﬁgMaps and Secrets Weights, thresholds, budgets (ConﬁgMaps). API keys, passwords (Secrets)
Probes, requests, limits Liveness and readiness on every service. Requests and limits from
measurements (kubectl top )
Autoscaler On the API gateway
NetworkPolicy Only M5 can reach the internet
Rolling update and rollback Update an image, then roll back a bad release
9.2 Example objects and commands
apiVersion: apps/v1
kind: Deployment
metadata: { name: verdict }
spec:
  replicas: 2
  selector: { matchLabels: { app: verdict } }
  template:
    metadata: { labels: { app: verdict } }
CS4032 Semester Project: Guide Page 6 of 8

## Page 7
    spec:
      containers:
      - name: verdict
        image: registry/verdict:abc1234
        ports: [{ containerPort: 8000 }]
        envFrom: [{ configMapRef: { name: verdict-config } }]
        readinessProbe: { httpGet: { path: /ready, port: 8000 } }
        livenessProbe:  { httpGet: { path: /health, port: 8000 } }
        resources:
          requests: { cpu: 100m, memory: 128Mi }
          limits:   { cpu: 500m, memory: 256Mi }
---
apiVersion: batch/v1
kind: CronJob
metadata: { name: scout-hn }
spec:
  schedule: "0 */6 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
          - { name: scout, image: registry/scouts:abc1234, args: ["--source", "hn"] }
kubectl get pods -n idea-validator              kubectl logs deploy/verdict -n idea-validator
kubectl describe pod <name> -n idea-validator   kubectl top pods -n idea-validator
kubectl rollout status deploy/gateway -n idea-validator
kubectl rollout undo   deploy/gateway -n idea-validator
9.3 NetworkPolicy
Create a default-deny egress policy for the namespace, then allow DNS, traﬃc between your services,
and internet egress only for the M5 pods (selected by label).
Check that your cluster's network plugin enforces NetworkPolicy. Some default local setups do not. If
yours does not, use one that does (for example Calico or Cilium).
Test it: from a non-M5 pod try to reach an external address and show it failing, then do the same from
M5 and show it working.
10. Tuning the verdict
1. Build your own labelled set: ideas with proﬁles and a human verdict for each, including clear GOs, clear
NO-GOs, borderline cases and thin-evidence cases. Label carefully (ideally both members label
independently, then resolve diﬀerences) and note who labelled what. Use it only for tuning and
measuring, never for training the scoring model.
2. Run the system on every labelled idea and build a confusion matrix of your verdicts against the human
ones.
3. Change T_go, T_no, ﬂoors and weights to improve agreement. Calling GO on an idea experts marked
NO-GO is worse than missing a good idea, so report that error separately.
4. Keep the ﬁnal values in the ConﬁgMap, and show the before and after matrices in your report. Do not
ﬁt the values so tightly to your labelled set that they fail on new ideas.
Rubric ﬁle. Write one versioned ﬁle per dimension, with an anchor for every score from 0 to 5 and at least
one worked example per level:
dimension: demand_pain
version: 3
scale: 0-5      # higher is better for the student
anchors:
  5: "Five or more independent sources on 2+ platforms show the same recurring
      problem, with growth in the last 6 months."
  3: "Two or three sources show the problem, no clear growth."
  1: "A single weak or old mention."
  0: "No evidence of the problem."
features: [n_sources, n_platforms, complaint_count, trend_growth]
output_schema: score, confidence, evidence_ids, reason
examples:
  - { input: "...", expected: { score: 5, evidence_ids: ["..."] } }
CS4032 Semester Project: Guide Page 7 of 8

## Page 8
11. Templates
11.1 Design decision record
Write at least 3, one page or less each, in docs/decisions/ .
Title:     Use hybrid search for the knowledge base
Status:    Accepted
Context:   Vector search alone missed exact product names in our test queries.
Options:   (1) vector only, (2) keyword only, (3) hybrid with reranking
Decision:  Hybrid with reranking.
Why:       Recall at 5 improved from 0.62 to 0.81 on our 20 queries.
Cost:      One more service to run, about 80 ms more per query.
AI use:    Drafted by AI, options and numbers checked and changed by us.
11.2 AI-usage log and contribution table
Date Tool What you asked for What you changed Why
[ ] [ ] [ ] [ ] [ ]
Area Member 1 (name, roll no.) Member 2 (name, roll no.)
Modules owned [ ] [ ]
Pull requests authored / reviewed [ ] [ ]
Approximate hours [ ] [ ]
Signature
12. Common mistakes
One long prompt that "does everything", with no limit on retries, debate rounds or spending.
Caching a verdict without the proﬁle and rubric version in the key, so old answers survive a rule
change.
Letting a model, instead of M11, decide or adjust the verdict.
Scores or claims with no evidence id, or a competitor that is not in the knowledge base.
Calling the model or scouts directly from the browser, or hard-coding localhost  in an image.
Testing retrieval only by eye, or splitting text without keeping the card id.
Ideas that are renamed copies of existing products, or that ignore the student's hours.
Leaving Docker, Jenkins and Kubernetes to the last days. Get a thin version of everything running end
to end on Kubernetes early, then improve each part.
CS4032 Semester Project: Guide Page 8 of 8
