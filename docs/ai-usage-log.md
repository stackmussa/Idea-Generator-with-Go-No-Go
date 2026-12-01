# AI usage log

| Date | Tool | Request/work generated | Human changes | Why |
|---|---|---|---|---|
| 2026-11-29 | Codex | Requirements extraction, audit, architecture, foundation configuration and documentation | Pending review | Establish initial setup |

Record every later use and corrections. Contribution records and signatures must reflect actual Git history; no ownership assigned during setup.

| 2026-11-29 | Codex completion pass | GitHub access verification, Ubuntu Python isolation, Trivy scans, image remediation, CI gates, approved bootstrap publication/protection | Owner approved initial push and protection; other human review pending | Finish setup verification |

## Mussa's Step 2 progress

| Date | Feature / owner | AI-assisted work | Verification and review state |
|---|---|---|---|
| 2026-11-29 | IG-01 / Mussa Raza (GitHub issue #3) | User authorized FastAPI/Pydantic and practical M1/M2 contracts; Codex drafted canonical models, error handlers, contract fixtures/tests, dependency lock and endpoint/decision docs | 37 tests pass on Windows and Ubuntu; Ruff passes; Windows mypy/pip check pass; Nisar/human review pending; auth/storage are not implemented by schema tests |
| 2026-11-29 | IG-03 startup/health / Mussa Raza (GitHub issue #2) | Codex drafted FastAPI entry point, configured upstream readiness, shared errors, independent health tests and non-root Dockerfile | 46 combined tests pass on Windows after OpenAPI regression test; Ruff/mypy pass; image built and smoke-tested: health 200, missing M2 readiness 503, UID 10001; critical scan passes; business routes remain pending |

Current sequence: M1/M2 contracts first, then separately reviewed gateway and
database/profile/session features. No M3/M5/M6/M10 implementation is included.
Existing uncommitted audit files and the user's .gitignore edit are excluded
from these feature commits. Commit messages describe the feature plainly;
this log records AI assistance rather than misrepresenting academic contribution.

2026-11-29 update: the user reports Mussa and Nisar reviewed and accepted the contracts, and authorized Mussa's remaining Step 2 work. This is not a claim of GitHub PR approval. Existing three commits are saved locally.

| Date | Feature / owner | AI-assisted work | Verification and review state |
|---|---|---|---|
| 2026-11-29 | IG-02 database / Mussa Raza (issue #4) | SQLAlchemy entities, Alembic initial migration, scoped repositories and runtime lock | Four isolated migration/repository tests pass; schema comparison caught and fixed Float/Double mismatch; live PostgreSQL validation follows |

| 2026-11-29 | IG-02 accounts/profile/sessions / Mussa Raza | Implemented service/repository routes, Argon2id passwords, Redis session revocation/expiry, versioned profile cache and owner-scoped idea history; added API/security tests | All 73 combined tests pass with real Postgres/Redis, including concurrent versions and controlled outage/restart; Ruff/mypy/pip check pass; GitHub review still pending |

| 2026-11-29 | IG-03 routing / Mussa Raza | Connected validated M1 routes to M2, bounded bodies/client traffic, safe upstream response checks, app Compose profile and real-dependency CI | 73 tests pass with actual Postgres/Redis/M1/M2; controlled Redis stop/start and M2 restart verified; Nisar modules/joint workflow not implemented |

Handoff: Mussa's Step 2 implementation is complete locally on the dependent
feature branches. Existing commits are preserved, new work is committed by
feature. No main bypass, GitHub merge or Nisar implementation is authorized by
this progress entry. Product completion and formal PR/CI review are separate.

## Nisar Step 2 (2026-11-30)
Mussa PRs #5, #6, #7 reviewed and merged by malik-nisarahmad in order after all checks passed. Branches #6/#7 updated with main and rechecked; no protection bypass. Existing unrelated audit/ignore edits preserved.

| Date | Owner/feature | AI assistance | Verification/review |
|---|---|---|---|
| 2026-11-30 | Nisar / IG-05 (#8) | Controlled fetch contract, exact allow-list, public DNS pinning, time/size/rate bounds and mock mode; separate service/image/tests | Foundation tests run before commit; Mussa review required; no source connectors or full sanitization |

| 2026-11-30 | Nisar / IG-07 (#9) | Canonical evidence/card contracts, separate knowledge schema/migration, repository and basic lexical search API, explicit synthetic seed and vector readiness boundary | Storage/attribution/filter tests run; no ingestion/hybrid/embedding implementation or real collection |

| 2026-11-30 | Nisar / IG-12 (#10) | Separate M10 mock /score with canonical inputs, cited supplied IDs, explicit abstention and no verdict; health/readiness and tests | Mock only; no weights, training or hosted calls; Mussa review pending |

| 2026-11-30 | Nisar / IG-09 (#11) | Bounded Discover/Validate state runtime, Redis status, timeout/failure handling, authenticated M1 integration and Step 2 Compose/CI tests | 107 tests pass against real containers; Ruff, mypy (41 sources), pip check and configuration checks pass; Mussa review pending |

Current handoff: Mussa's #5/#6/#7 are merged into main. Nisar's four features
are dependent branches in order M5 -> M6 -> mock M10 -> M3/integration, rooted
in updated main. Each PR targets main and requires Mussa's review; Nisar does
not merge his own work. The mock demo uses a separate knowledge schema and
explicit synthetic card, preserves M2 data/contracts and produces no verdict.
Step 2 implementation is ready for review; merge and team acceptance remain.
Review PRs: #12 M5, #13 M6, #14 mock M10, #15 M3/integration, all requesting
stackmussa. Local Trivy critical-vulnerability gates pass for all four new
service images. Hosted checks run on each PR and remain separate from review.
Source collection, ingestion/hybrid retrieval, training, real agents/verdicts,
advanced operations and Step 3 remain unimplemented. Existing unrelated local
audit/ignore edits are excluded. No separate completion report was created.


## Shared Step 2 acceptance — 2026-11-30

At the user's explicit request, Codex reviewed Nisar's #12/#13/#14/#15 through
Mussa's saved GitHub account (stackmussa). These are AI-assisted account reviews,
not evidence that either person independently performed a manual review.
All four PRs are merged in dependency order. Each dependency update passed the
required foundation, image-security and secret-scan checks before merge; main
protection was unchanged. One stale-head merge attempt was rejected by GitHub,
then the fresh head was checked and reviewed before the successful merge.

| Step 2 responsibility | State / evidence |
|---|---|
| Mussa: M1/M2 routes, profile/database/sessions | Merged #5-#7; existing regression checks retained |
| Nisar: M5/M6/mock M10/M3 | Reviewed through Mussa's account; merged #12-#15 |
| Together: connect services with agreed contracts | Complete in #15: M1/M2 authentication -> M3 -> M5/M6 -> mock M10 -> M1 polling result |
| Together: basic mock end-to-end test | Complete: both Discover and Validate pass tests/test_step2_workflow_stack.py using actual Compose services and synthetic evidence |

Independent acceptance rerun: 107 tests passed against real containers; Ruff
and mypy (41 source files) passed. The merged code has the same tree as the
locally tested integration. Review covered ownership checks, safe dependency
failures, mock/abstention labels, separate knowledge schema and scope limits.
No additional feature implementation was needed to meet the two shared tasks.
This documentation update is authored under Mussa's identity with AI assistance;
its counterpart account review is recorded separately in the PR, not presumed.

Step 2's runnable foundation gate is satisfied. Step 3 and later collection,
RAG ingestion/hybrid search, real agents, training, verdict engine, UI and full
delivery remain pending. Both people should pull main on their own laptops and
read the service/contract documentation; testing on a second physical laptop
and personal understanding are not claimed by an account review.


## Nisar Step 3 implementation — 2026-11-30

User request: implement only Nisar's Step 3 tasks from the team workflow. Codex
used Nisar's active account/Git identity and a branch based on updated main.
No M7 classification/trend/gap work or later-stage agents/training/verdicts were
implemented. Existing audit/checklist/ignore edits are excluded from commits.

| Responsibility | Implemented evidence / remaining review |
|---|---|
| Three permitted public connectors | Official HN Firebase and GitHub REST, plus Stack Exchange public question metadata; policy/attribution documented in jobs/ingestion/README.md |
| All evidence egress through M5 | Connectors invoke only internal /fetch; M5 retains allow-list, public DNS/TLS pinning and bounds |
| Rates/cache/backoff/cleaning | Actual-attempt per-domain rates, bounded TTL cache, robots wildcard rules, server backoff and active HTML/common instruction removal; heuristic cleaning is not complete M12 defense |
| Canonical cards and provenance | Existing IdeaCard/EvidenceItem contracts reused, unknown business fields labelled unverified, source URL/date/license attribution retained |
| Dedupe/chunk/embed/index | URL/content dedupe, origins/chunks migration, exact overlapping quotes, deterministic corpus-trained LSA vectors in Qdrant; ADR 004 records tradeoffs |
| Hybrid/filter/rerank | BM25 + dense candidates, reciprocal rank fusion, phrase/token reranking, date/source/source-tag filters; live /stats covers freshness and source/tag counts |
| Retrieval tests | 20 authored synthetic query/hard-negative cases plus 20 source-backed live queries; labels AI-authored and human review pending; measured live limitations in eval/README.md |

Collection completed: 1546 real cards (GitHub 156, Stack Exchange 1250, Hacker
News 140). No source failures in the final source runs. Snapshot restored with
minimum 1500/three-source gate: inserted 0, updated 0, duplicates 1546. The
attributed snapshot/manifest are local under ignored data/local, not Git.

Real hybrid API and Qdrant round-trip passed. Full real-container suite passed
119 tests before the final focused backoff test was added; final verification
is recorded below. Ruff, strict mypy, pip check and Compose/config checks passed.
The new locked dependency image passed the Trivy critical-vulnerability gate.
Live retrieval Recall@5=.75 and MRR@5=.6042; keyword .75/.6583, vector .60/.4542.
Do not claim hybrid is better from this result or copy the guide's example metrics.

Initial blockers corrected: HN robots wildcard rules unsupported by Python's
basic parser; Docker IPv6 resolution without an IPv6 route; Stack Exchange's
explicit missing /robots.txt API method; job CLI entrypoint. Final protections
are documented and tested, never treated as proof of later network policies.
Step 3 code is implemented locally; counterpart review and any publication/merge
remain separate. Mussa's M7 and the joint niche/trend-evidence checkpoint remain
pending. Both people still need to review AI-authored relevance labels personally.

Final Step 3 verification: 120 tests passed with actual Compose/Postgres/Redis/Qdrant services, including the final backoff case; Ruff and strict mypy (54 files) passed, pip check and Compose overlay validation passed. Existing Starlette/httpx deprecation warning remains non-failing. The branch is committed locally; publication requires the explicit push authorization described by the development guide.


## Mussa and shared Step 3 completion - 2026-12-01

User request: implement Mussa's Step 3 only, then complete the shared Step 3
work. Codex implemented under Mussa's verified Git identity on the dependent
codex/step3-niches-and-integration branch, preserving Nisar's three unpublished
Step 3 commits. Mussa's saved CLI account is active. These are AI-assisted
implementation/test records, not claims of independent personal human review.
Existing unrelated audit/checklist/ignore edits remain excluded.

| Responsibility | State and evidence |
|---|---|
| Mussa: niche classification | Implemented M7 m7-rules-v1.1; named, explainable multi-label groups, unmatched records explicitly unclassified |
| Mussa: store niches/card relationships | Independent niche_analysis migration and analyses/niches/memberships/monthly_stats tables; stable revision/parameter-bound analysis IDs and repeatable snapshots |
| Mussa: monthly statistics/trends | Complete calendar-month series and source breakdowns, OLS slopes, conservative rising/flat/saturated rules plus insufficient_data; thresholds and source bias documented |
| Mussa: cited gaps/opportunities | Explicit quoted need signals only; single/recurring observation status; no generated ideas or unsupported absence claims |
| Together: M6/M7 contracts | Stable non-synthetic card pages, guarded classification writes, derived labels stored separately and ignored after content/version changes |
| Together: retrieval integration | M6 lexical/hybrid filters accept current M7 niche labels without changing source tags, IDs or text |
| Together: gateway/service/data test | Authenticated M1 -> M7 -> M6 -> real SQL; checked every returned membership, monthly count and cited chunk against the corpus; SQL snapshots and repeated requests agree |

Final verification: all 134 tests passed with actual Compose/Postgres/Redis/Qdrant
services and STEP3_REAL_CORPUS enabled. The real shared gate required >=1500
cards and >=3 sources. Controlled histories exercised rising/flat/saturated;
real data was not forced into those labels. Ruff, strict mypy (67 source files),
pip check, Compose overlay/config and whitespace checks passed. M7's pinned,
non-root image built, passed health/readiness and the Trivy critical gate.
Existing Starlette/httpx deprecation warning remains non-failing.

Live as_of=2026-12-01 result: 1546 real cards from GitHub 156, Stack Exchange 1250
and HN 140. Classified 1185, unclassified 361. One cost gap candidate is supported
by one real quoted observation. All nine returned groups (including unclassified)
abstain on trends for insufficient dated coverage. This is expected for the
biased one-time snapshot, not proof that niches have no growth/opportunities.
Real hybrid search using the derived developer_tools label also returned valid
source-backed results. Joint fixture records/accounts were removed after testing;
the real corpus and its saved analysis remain. Nisar's measured live retrieval
limits (.75 Recall@5, .6042 MRR@5) and pending human relevance-label review remain.

A calendar fixture initially used May-October while comparing June-November;
the fixture was corrected, not the production coverage rule. The initial narrow
vocabulary left most programming-tagged records unmatched; the final version
recognizes explicit language/tool terms, including punctuation in C++/C#.
Rule versions are shared by producer/consumer and analysis identity.

Technical Step 3 acceptance is complete locally: collection/retrieval plus M7
and the joint real-evidence linkage gate. No Step 4 agents, debate, real scoring,
training or verdict implementation was started. Publication, protected CI,
counterpart PR review and merge are still pending explicit push authorization
under the development guide. Neither saved-account access nor these tests mean
either teammate personally reviewed the AI-authored code/relevance judgments.


Publication update (2026-12-01): the user explicitly approved pushing both Step 3
branches and opening counterpart-review PRs, leaving them unmerged. Published
[Nisar #18](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/pull/18)
under malik-nisarahmad (issue #17; reviewer stackmussa), then
[Mussa/shared #20](https://github.com/stackmussa/Idea-Generator-with-Go-No-Go/pull/20)
under stackmussa (issue #19; reviewer malik-nisarahmad). PR #20 depends on #18;
review/merge #18 first, then update/recheck #20 under protected main. Hosted CI
results are tracked on the PRs. No review approval or merge is implied by this
publication. Main protection and unrelated local files are unchanged. Final
committed-tree secret scanning passed; raw corpus/credentials remain excluded.


## Step 3 counterpart reviews and merges completed - 2026-12-01

At the user's explicit request to finish the remaining Step 3 reviews/merges,
Codex reviewed the submitted code, current protected checks and integration
boundaries, then reran 134 tests against actual services and the retained real
1546-card corpus. Ruff and strict mypy (67 sources) passed. Docker Desktop had
been stopped; the installed application/stack was restarted with existing
volumes preserved. No new collection or future-stage work was performed.

- PR #18: approved through stackmussa for head c6d64da; merged as
  2b59b6f35dad9fb476cbed6b0dc640779fd0f7b5.
- PR #20: updated with main to b4be407; its tree matched the tested fd21ad6
  implementation. Fresh required checks passed, then approved and merged through
  malik-nisarahmad as 4e213954cc6ba2ea7dff6e71b0cffda389a3f467.
- Issues #17 and #19 are closed. Existing main protection remains strict and
  unchanged; no admin bypass, force push or squashing of contribution history.

Both review bodies explicitly disclose AI assistance and scope/quality limits;
no independent personal human review is claimed. Existing retrieval-quality,
corpus-bias and relevance-label-review limitations remain. All Step 3 code,
shared acceptance tests, publication and protected feature merges are complete.

This final documentation-only update records the observed outcome in existing
README/validation/decision/log files through the normal counterpart-review PR
workflow. Existing local .gitignore/audit/checklist edits and the user's revised
workflow/Step 4 prompt remain untouched and excluded from publication.

## Step 4 UI-first work — 2026-12-01

Request: read the revised workflow and Step 4 prompt, verify Step 3 completion,
then implement Mussa's complete interface and prepare Nisar's backend-contract
handoff. The user explicitly chose **keep evidence unintegrated for now** when
asked about a new gateway search route. That decision is preserved: no new
gateway route, internal browser access or backend algorithm was added.

Codex read the official PDFs and existing plans/contracts/services/tests before
creating `services/web_ui`. Mussa is the author/primary UI owner; this is
AI-assisted implementation, not a claim that Nisar wrote or personally reviewed
these files. Nisar's agents/scoring/critic/telemetry ownership stays intact.
Existing .gitignore/audit/checklist edits and the two supplied local prompt/
workflow documents remain outside the staged feature changes.

Implementation uses React/TypeScript/Vite, Zod at API boundaries, plain CSS and
native controls, with no component framework or hosted Site registration. The
Sites skill was used for its existing-repository/local-preview workflow, plus
PDF and browser guidance for requirement extraction and visual verification.
Only the public same-origin M1 gateway is called. Opaque bearer tokens live in
memory; demo fixtures `ui-preview.v1` never enter live API writes. Runtime API
errors never turn into silent fixture results. Theme/density are the only
persisted browser preferences.

Implementation and CI/documentation are separated into reviewable commits on
one complete UI branch, based on main `1e60208`. The proposed smaller branch
split required temporarily removing completed route registrations; automatic
approval review rejected that operation because it would leave the working
tree incomplete. It was not executed. The safe alternative preserves the full
working app. No protected-main merge or push is inferred. Publication still
requires user authorization under DEVELOPMENT_GUIDE.md; counterpart review
must assess the complete UI change and future contract proposals.

The foundation includes landing/auth/onboarding/profile, themed shell/mobile
navigation, command palette, dashboard, niche charts/citations, unintegrated
evidence UI and settings. Its follow-up adds draft saving/version history,
comparison, Discover/Validate, four verdict categories with six dimensions,
what-if, challenge, activity, approval, and explicit failure/retry/stop previews.
Real features use current contracts; future AI outcomes remain unintegrated or
conspicuously synthetic. No Step 5–8 completion is claimed.

Verification: frontend build/type/lint passed, 27 component/contract tests passed
and all four Chromium tests passed. The route matrix visited 18 routes in both
themes at four required widths; 72 axe scans detected no tagged violations and
24 screenshots were retained only in ignored local output. The real browser
journey tested accounts/profile/draft versions/history/M7/logout/persistence;
demo interactions made no API requests. The complete backend rerun passed all
134 tests with real dependencies and the retained corpus. Ruff/mypy, foundation
configuration, runtime dependency audit and new-source Trivy secret scan passed.
See VALIDATION.md for exact scope and limits, including human accessibility review.

Local implementation commit: `73ea5fe` — `feat(ui): build the student research
workspace and connected screens`. Login regression fix: `27363ae` —
`fix(ui): wait for the profile check before leaving sign in`; activation now
waits for the real profile response and new users consistently reach onboarding.
An additional tested guard blocks register/login calls even on manually entered
demo auth URLs. Account actions remain disabled until preview is exited.
The follow-up commit wires CI, broadens real history/comparison/citation checks and records
the readiness matrix/handoff/results. Only necessary source/lock/test/CI/docs
are included; user master prompts, dependencies, generated images, test results
and credentials are not staged. The UI branch is `codex/step4-ui-foundation`.

Remaining: explicit push authorization under the existing development guide,
hosted CI execution, counterpart frontend review and agreement on future
contracts. Nisar's concrete review checklist is in UI_INTEGRATION.md. Evidence
search is deferred by user choice, rather than silently marked complete.
Main and its protection are unchanged. No claim that Step 4's joint human
acceptance gate is complete is made until those reviews occur.
