# Shared M1/M2 contracts

Canonical code: `shared/contracts.py`. Import these Pydantic models in services;
do not copy them or maintain another handwritten JSON Schema. OpenAPI and
`model_json_schema()` derive from this same source. `shared/api.py` supplies
HTTP error handling and request IDs for M1/M2.

Status: `m1-m2.v1.1`; the user authorized the password/profile revision on 2026-12-01.
The original v1 was adopted under the user's 2026-11-29 authorization.
The user reports both teammates reviewed and accepted these contracts. Formal
GitHub review/merge remains separate. Models validate data; M2 now implements
authentication/persistence in services/profile. Contract fixtures remain distinct
from real API/dependency tests.

## Profile from the official guide

StudentProfileInput has skills, hours_per_week, weeks_available, team_size,
compute, goal, interests. StudentProfileResponse adds server-owned user_id,
profile_version and updated_at; input forbids those server-owned fields.

```json
{"skills":["Python","React","SQL","Git","Research"],"hours_per_week":10,"weeks_available":12,
 "team_size":2,"compute":"laptop","goal":"course_project","interests":["education"]}
```

New writes require 5–20 skills. Interests default empty; max 30. Responses still
accept legacy profiles with 0–50 skills so their owners can sign in and update
to the new bounds. No database migration is needed. Searchable grouped selectors
show removable bubbles. Custom labels stay in that student's profile arrays;
they never modify a global skills/interests catalog.
Labels trim whitespace, reject blanks, max 64 characters, no duplicates ignoring
case. Hours are finite numbers 0-168/week; zero permits honest infeasibility.
Weeks: integer 1-104; team size: integer 1-100. Reject numeric strings and booleans.
Upper bounds are application assumptions, not added course requirements.
Compute: laptop/free_gpu/paid; goal: startup/portfolio/course_project.
Unknown fields rejected. IDs are UUIDs; timestamps require offsets, emit UTC.
Profile versions start at 1, increment atomically on each persisted update.

## Endpoints and response models

No new URL prefix; the schema set is versioned as m1-m2.v1.1. M1 is public;
M2 owns auth/persistence. Forward bearer credentials, never trust a client user_id.

| Method/path | Request | Success | Authentication |
|---|---|---|---|
| POST /auth/register | RegistrationRequest | 201 UserResponse | Public, rate-limited |
| POST /auth/login | LoginRequest | 200 SessionResponse | Public, rate-limited |
| POST /auth/logout | No body | 204 empty | Current bearer; revoke that session |
| GET /profile | No body | 200 StudentProfileResponse; 404 if absent | Current bearer user |
| PUT /profile | StudentProfileInput, full replacement | 200 StudentProfileResponse; creates if absent | Current bearer user |
| GET /health | No body | 200 status/service | Public liveness |
| GET /ready | No body | 200 dependencies ready; 503 otherwise | Internal probe |

PUT creates initially and replaces subsequently: no competing POST/PATCH profile
endpoint. UserResponse is only id/email/created_at, never password/hash.
Registration does not log in automatically; call /auth/login separately.

## Authentication/session implementation rules

- JSON email/password at registration/login. Strip/casefold email including local
  part for account identity; syntax validation, no DNS lookup. This is an app rule.
- Registration passwords: 8–128 characters including a non-alphanumeric,
  non-whitespace character, such as $, @, # or &. Login preserves access to
  existing accounts without imposing the new composition rule. Never trim or
  casefold passwords. SecretStr masks model repr/serialization. M2 stores Argon2id
  hashes, not passwords or reversible encryption.
- Login returns access_token, token_type=bearer, expires_in seconds. The token
  is intentionally present in the login JSON and excluded from repr; never log
  response bodies, passwords or authorization headers. Use HTTPS in deployment.
- Opaque random tokens (>=32 cryptographically random bytes), not JWT. Initial
  session TTL 3,600 seconds, configurable; no refresh token in this foundation.
- Redis key `ig:session:<sha256(raw-token)>`; value SessionRecord(user_id,
  created_at,expires_at). Never store raw token. Set Redis TTL and validate expiry;
  logout removes this session. Redis outage fails closed with 503.
- Missing/invalid/expired bearer: 401 plus WWW-Authenticate: Bearer. Wrong login
  email/password: identical 401 invalid_credentials. Duplicate normalized email:
  409 conflict. Rate limiting and enumeration policy require service tests.
- Caches must include owner/idea, profile_version and rubric_version as relevant.
  CacheVersions validates both versions. Change/invalidate keys on update, bound
  TTL. Redis session/cache behavior is now implemented and tested in services/profile.

## Errors and request context

```json
{"error":{"code":"validation_error","message":"Invalid request"},
 "request_id":"00000000-0000-0000-0000-000000000001"}
```

Cases: 401 authentication_required/invalid_credentials; 403 forbidden;
404 not_found; 409 conflict; 413 request_too_large; 422 validation_error;
429 rate_limited; 503 dependency_unavailable; 500 internal_error.
Call configure_api(app) before registering routes. It installs the handlers and
declares ErrorResponse in OpenAPI, including the actual validation-error shape.
Domain routes may call error_response(...) with an appropriate safe code.
Never expose raw Pydantic errors, input values, tracebacks or connection details.
Reuse incoming X-Request-ID only if valid UUID, otherwise generate one; return it
in error JSON/header. Cache-Control: no-store. IDs are correlation, not auth.
Declaring 413/429 does not implement body-size/rate protections: those are gateway
and service work. CORS/proxy trust must be configured deliberately later.

## Other M2/future boundaries

IdeaInput/IdeaResponse/IdeaVersionResponse define initial idea/version shapes:
title max 160 and nonblank text max 10,000; source own/generated. Ownership,
identity/version/timestamps server-owned; generated writes require trusted
workflow integration. The models alone do not implement storage; services/profile now provides owned idea/version persistence.

Nisar can import StudentProfileResponse and error conventions directly. Shared
changes require producer/consumer review. Evidence/card/scorer, run/events,
challenge/what-if/approval/trace contracts are separate future work, not completed
by this M1/M2 set.

## Verify

```text
python -m pip install -r requirements.lock.txt -r requirements-dev.lock.txt
python -m pytest tests/test_contracts.py tests/test_api_contracts.py -q
python -m ruff check shared tests/test_contracts.py tests/test_api_contracts.py
python -m mypy shared
```

The guide specifies fields/capabilities. UUIDs, full PUT semantics, case-insensitive
accounts, bounds, Argon2id and opaque Redis sessions are adopted implementation
choices. Nisar must review them and both laptops should run contract tests before
merge. Review is not presumed from Mussa's implementation authorization.

## Step 2 additive endpoints

POST /ideas (201 IdeaResponse), GET /ideas (200 list[IdeaResponse]), and
GET/POST /ideas/{id}/versions use the authenticated owner. Version POST accepts
the new IdeaVersionInput {"text":"..."} and returns 201 IdeaVersionResponse.
This is append-only text persistence, not M11 what-if execution. GET pagination:
limit default 20, range 1-100; offset >=0. Generated-source writes are forbidden
on this public route until a trusted workflow path is implemented. Gateway may
return 502 dependency_unavailable if M2 violates its response contract; it never
forwards redirects or extra private fields. See services/profile/README.md.


## Nisar Step 2 additive contracts

Mussa's contracts remain canonical. New models import them:

| File | Shared contracts / internal endpoints |
|---|---|
| shared/tool_contracts.py | FetchRequest/FetchResponse; M5 POST /fetch, explicit mock flag |
| shared/evidence.py | IdeaCard, EvidenceItem, SearchRequest/SearchResponse; M6 POST /search |
| shared/scoring.py | ScoreRequest/DimensionScore; M10 POST /score, mock-only, abstains without citations |
| shared/workflow.py | DiscoverRequest, ValidateRequest, WorkflowInput, RunAccepted/RunRecord, FoundationResult |

Public additions: authenticated POST /discover and POST /validate return 202
RunAccepted; GET /runs/{UUID} returns the owning RunRecord. M1 retrieves the
profile from M2; client-owned profile/user IDs are rejected. Run status follows
queued/fetching/retrieving/scoring/completed or failed, with bounded safe error
codes. Redis persistence expires after an hour. These are polling endpoints,
not the future SSE/approval/history contract.

Evidence IDs are card_id#cN and must match card_id; responses retain source, URL,
quote, retrieval timestamp and synthetic marker. Retrieval is basic lexical
matching, not embeddings or hybrid RAG. M10 validates six possible dimension
names, rubric version, 0-5 score, confidence, features and cited supplied IDs;
this demo invokes demand_pain only and never computes a verdict. Missing evidence
returns abstained=true, score=null, confidence=0. Successful mock scores are
fixed 2.5/0.1 with mock=true and model=mock-step2@v1.

FoundationResult always labels stage=step2_foundation and mock=true. Empty
retrieval is valid. All endpoints reuse shared.api safe errors and request IDs.
See service READMEs for configured limits, assumptions and later-work boundaries.


## Step 3 M6/M7 additions

shared/niches.py is the additive canonical contract. CardPage carries at most 200
IdeaCards, total/offset and SHA-256 corpus revision; M6 GET /cards excludes synthetic
records. NicheRequest accepts as_of/months/source/niche. POST /niches/analyze is
M1's authenticated facade for internal M7 POST /analyze. NicheAnalysis includes
analysis_id, rule version, revision, named groups/member IDs, monthly source
counts, slope, conservative trend label, and cited GapCandidate records.
Shared schemas reject unknown inputs, invalid date/month ranges, mismatched
member counts, synthetic/out-of-group citations and inconsistent totals.

M7 publishes NicheAssignments through internal M6 POST /classifications, using
original-card content hashes and the exact corpus revision. Complete unique
assignments are required; stale updates return 409. Derived labels are stored
separately and ignored after card content/rule version changes. Existing search
contracts now filter by supplied tags or current M7 labels; quoted text/IDs stay
unchanged. No public upstream URL, user ID or service selection is accepted.
See M7 README for thresholds, storage/migrations, bounds and interpretation.

## Step 4 browser adapters and future review

The React client runtime-validates the existing M1/M2 and M7 response shapes in
`services/web_ui/src/services/contracts.ts`. The Python models above remain
canonical. The user's follow-up authorizes the password/profile validation
revision and authenticated M1 POST /evidence/search, reusing canonical M6
SearchRequest/SearchResponse. M6 remains internal and never receives browser
bearer credentials. Niche responses retain canonical real EvidenceItems. See `docs/UI_INTEGRATION.md` for the route
matrix, supported filters and proposed future contract families. Those proposals
and `ui-preview.v1` fixture data await Nisar's producer/consumer review; they
must not be treated as approved live AI/event/verdict contracts.

## Step 5 contracts — local implementation, real inference pending

`shared/decision.py` now defines EvidenceSnapshot, GateInputs, DecisionInput,
Decision, ModelContext/BaseScoreRequest, Candidate/ModelTask, ProductRun and
PersistEvaluation/EvaluatedIdea. `shared/scoring.py` adds optional extractive
gate facts and rejects non-finite features. Every boundary rejects unknown fields.
M11 alone computes verdicts; M10 can emit scores, abstentions and supported facts.
See [Step 5](../docs/STEP5.md) for endpoint payloads, policy versions, conservative
source independence/effort/risk assumptions and pending acceptance. These are
implemented contracts, not proof of real-model E2E or counterpart approval.
