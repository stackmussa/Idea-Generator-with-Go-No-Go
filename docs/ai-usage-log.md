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
