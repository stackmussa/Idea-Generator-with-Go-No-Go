# Step 4 interface, API inventory and Nisar handoff

**Step 6H update (2026-12-06):** The integrated gateway and M3 were exercised
with the base scorer. Profile and session requests, readiness, trace, metrics,
budget approval and decline worked on the observed paths. Live Validate ended
failed with no accepted result; Discover was canceled before completion. The
Step 6G frontend unit and CI checks passed. The live gateway browser test and
demo-mode dark/light accessibility, layout and recovery checks passed; 25
screenshots were captured locally. Complete live workflow activity, challenge,
budget approval and recovery acceptance remain open. See
[STEP6H.md](STEP6H.md) and [STEP6_ACCEPTANCE.md](STEP6_ACCEPTANCE.md).

**Step 6G update (2026-12-06):** The historical Step 4 table below remains as
an original interface snapshot. Current activity, approval, challenge and
evaluation-history integrations are documented in [STEP6G.md](STEP6G.md).
They use the authenticated M1 endpoints; live model acceptance and human
review remain pending.

Step 5 model migration: authenticated M1 `GET /workflows/ready` relays the
M3-verified `scorer-model.v1` response. The browser validates the provider,
precision and revision shape and displays the model name from the response.
Stored verdicts continue using their original model labels.

**2026-12-02 update:** Step 5 producer/consumer code is now implemented locally.
The historical table below describes Step 4. Current run/result/history/what-if
and comparison endpoints, model-offline behavior and outstanding real-model
acceptance gates are recorded in [STEP5.md](STEP5.md). Real BF16 E2E remains
NOT VERIFIED; no integration success or team approval is inferred from fixtures.

Checkpoint: 2026-12-01. Owner: Mussa, with Codex assistance. Baseline main
`1e60208` includes the completed Step 3 counterpart reviews and merges. Sources
read: both official PDFs, the complete project plan, original workflow,
detailed distribution, revised UI-first workflow, Step 4 prompt, existing
schemas/docs/services/tests. No required source file was missing. Official
requirements outrank proposed plans. Revised Steps 5/6/7/8 now mean AI workflows,
fine-tuning/safety/AgenticOps, deployment, and final verification respectively.

Follow-up decision: authenticated M1 `POST /evidence/search` exposes the existing
M6 search contract. The browser calls M1 only; it cannot call internal M6
directly. Skills and interests use searchable suggestions and removable chips;
registration requires 8–128 characters and a special character.

## Routes and verified boundaries

All live calls below pass through M1, using the current opaque bearer token
after login. M2 schemas are `m1-m2.v1.1`; real M7 analysis is `m7-rules-v1.1`.
Success payloads are runtime-validated in `services/web_ui/src/services/contracts.ts`.
Errors retain canonical `{error:{code,message},request_id}` envelopes but the
browser displays a safe local message. No raw traceback or request body is
rendered. Pagination and source/date filters are described per row.

| Screen / route | Current gateway API and response | State / verification | Owner and next step |
|---|---|---|---|
| Public `/`, auth `/auth/register`, `/auth/login` | POST `/auth/register` → UserResponse (201); POST `/auth/login` → SessionResponse | Connected; registration password 8–128 with a special character; existing compatible logins | Mussa M1/M2; no reset/refresh APIs yet |
| `/onboarding`, `/profile` | GET/PUT `/profile` → StudentProfileResponse; missing profile is 404 | Connected; creation, update, version and re-login persistence checked | Mussa M2; profile lists/enums/bounds follow canonical Pydantic |
| `/app` | GET `/ideas?limit=100&offset=0`; GET `/health`, `/ready` | Connected for saved records/readiness; usage/cost not fabricated | Mussa M1/M2; readiness currently probes M2, not all AI services |
| `/app/niches` | POST `/niches/analyze` with months 6/12/24 and optional source → NicheAnalysis | Connected; real M7, corpus counts, sparse-data limits and citation provenance | Mussa M7; Nisar M6 supports canonical cards/classifications |
| `/app/evidence` | POST `/evidence/search` → canonical SearchResponse | Connected; authenticated search with source/niche/date/limit controls and exact citations | Mussa M1/UI, existing Nisar M6 reused |
| `/app/discover` | Existing POST `/discover` + GET `/runs/{id}` return **Step 2 foundation mock**, not product ideas | Not integrated for generation; explicit synthetic ranking/preferences | Mussa UI, Nisar M3/M8/M9; real Step 5 agent orchestration |
| `/app/validate` | POST `/ideas` source=own → IdeaResponse; POST `/ideas/{id}/versions` → IdeaVersionResponse | Connected for draft saving/versioning; AI validation unintegrated | Mussa M1/M2/M11 and Nisar M3/M9/M10; Step 5 scoring/gates |
| `/app/verdicts/:id` | No real verdict endpoint | Not integrated; four labeled fixture outcomes, six dimensions, gates, confidence, evidence, stability | Mussa M11 (Step 5); no frontend verdict computation |
| `/app/what-if` | No public what-if endpoint | Not integrated; explicit fixed before/after fixture, no live recomputation | Mussa M11 + Nisar scoring/orchestration; Step 5 |
| `/app/challenges` | No public challenge endpoint | Not integrated; local synthetic claim/reply preview | Nisar M12 + Mussa gateway/UI; Step 6 |
| `/app/history` | GET `/ideas` (latest 100); GET/POST `/ideas/{id}/versions` | Connected for immutable-title drafts/append-only text; verdict history unintegrated | Mussa M2; later store evaluation/config/model provenance |
| `/app/compare` | GET ideas + versions for two draft selections; no `/compare` API | Connected text comparison; scored comparison unintegrated, synthetic pair optional | Mussa M2/M11; Step 5 comparison contract |
| `/app/activity` | No live event/approval/trace APIs; GET run record is only mock polling | Not integrated; synthetic timeline, trace and local approve/decline dialog | Nisar M3/M12/M13, Mussa UI; Step 6 |
| `/app/settings` | POST `/auth/logout` → 204; local appearance settings | Connected logout; theme/density persist without account data | Mussa M1; clear client state even if revocation unavailable |
| `/forbidden`, unknown routes | No invented API | Helpful access/404 states; API 403 displays safe access error | Mussa UI |

Niche filters use exact existing source strings: github/hackernews/stackexchange.
Search/sort of names/trends and saved drafts is client-side within the loaded
set. No claim that 100 loaded ideas represents all account history. M7 returns
sampled publication patterns, overlapping memberships, corpus revision,
as-of date, source coverage and limitations. Its citations use the exact
`card_id#cN`, quote, source, HTTP(S) URL, retrieval timestamp and synthetic flag.
The contract has no publication date per citation: the UI does not invent one.
M6 IdeaCard retains published_at/fetched_at internally. Citation text is escaped;
URLs are scheme-validated and external links use noopener/noreferrer.

## U1–U10 coverage

| Official capability | Step 4 presentation and current function |
|---|---|
| U1 account and editable profile | Real registration/login/profile/update/logout; no stored browser token |
| U2 niche/general ideas and student fit | Discover preferences, profile fit panel, sample ranked cards; real generation pending |
| U3 visible agents/tools/cost | Activity timeline/expandable detail/trace UI; no live events represented |
| U4 expensive-search approval | Budget, spend, additional estimate, cap, approve/decline modal; demo only |
| U5 own idea and clarifications | Real draft/text save; future clarification forms and validation run explicitly unintegrated |
| U6 verdict, gates, six dimensions, evidence/confidence/stability | Complete review views; no algorithm promoted from fixture to live result |
| U7 improvements and recomputation | Fixed paired version preview; real scenario recomputation pending |
| U8 claim challenge | Claim selection/input and synthetic critic reply; backend critic pending |
| U9 history and comparison | Real text versions and two-draft selection; no pretend verdict history |
| U10 insufficient evidence explanation | No-score state, missing coverage, gaps, source/timestamp provenance and next steps |

## Future contract draft — ui-preview.v1, **not approved or implemented**

This section is a review artifact for Nisar, not an amendment to canonical
Pydantic models. Existing Step 2 RunRecord/FoundationResult must remain explicit
mock output until a separately versioned real workflow is agreed. Fixture
contracts live only in the browser preview and are blocked from API writes.
Never accept a client-supplied `synthetic:false` as proof of real evidence.

Proposed families for joint producer/consumer review:

| Family | Proposed minimum fields / invariants | Review owner |
|---|---|---|
| Discover request/result | optional niche + canonical profile version and preference; run_id, ranked idea IDs, profile-fit reasoning, citation IDs, model/rubric/config versions | Nisar M3/M8/M9, Mussa UI |
| Validate/clarification | own/selected idea ID+version; run_id; result-changing question IDs, answer bounds, status; evidence revision | Nisar M3/M9, Mussa M1/M11 |
| Six scores | Reuse shared.scoring.DimensionScore: demand_pain, competition, differentiation, feasibility, risk, learning; score 0–5 or null, confidence 0–1, evidence_ids, features, reason, rubric_version/model/mock/abstained | Nisar M10; Mussa consumes |
| Verdict | verdict enum GO/PIVOT/NO-GO/INSUFFICIENT EVIDENCE; weighted score 0–100 or null, hard gates/reasons, six scores, confidence, stable/BORDERLINE flag, least-confident sensitivity, missing evidence, configuration/model/rubric/profile/idea versions | Mussa M11; follow PDF §5.3 least-confident dimension rule |
| What-if/improvements | baseline immutable idea+evaluation version, bounded proposed change, server-generated new version/result/deltas, unchanged provenance; M11 recomputes | Mussa M11, Nisar M3/M10 |
| Challenge | owned run/idea version, claim/evidence IDs, user question, critic defend/revise/abstain result and evidence; revised evaluation version when needed | Nisar M12, Mussa gateway |
| Run events/traces | contract_version, run_id, monotonic sequence/event_id, timestamp, agent/stage/status, bounded tool metadata, citation IDs, duration/token/cost data, trace_id; resumable cursor and terminal/error events | Nisar M3/M13 |
| Approval | approval_id bound to run/user/action/version, current spend, estimated increment, budget cap/currency, expiry, approved/declined state; idempotent authorized POST, replay/expiry rejection and server enforcement | Nisar M3/M12/M13, Mussa UI |
| Comparison/history | two owned idea/evaluation version IDs, six dimension deltas, verdict/gate/stability deltas and compatible config metadata; bounded pagination and append-only history | Mussa M2/M11 |

Future endpoint names in the official guide are design targets, not available
routes: `/runs/{id}/events`, `/answer`, `/approve`, `/ideas/{id}/challenge`,
`/whatif`, `/compare`. Before implementation agree HTTP methods/statuses,
idempotency, pagination/cursor, ownership checks, disconnect/retry/expiry and
canonical errors. Do not invent an SSE token query string: browser credentials
must stay in authorized headers or a separately agreed secure session design.
No UI budget calculation authorizes actual spending.

## Verification and handoff

Frontend commands, privacy boundaries and design tokens are in the web UI
README. Actual test results are recorded in the existing `docs/VALIDATION.md`;
work completed, pending publication/reviews and user steering are recorded in
`docs/ai-usage-log.md`. Screenshots remain ignored local artifacts rather than
unnecessary binary files in GitHub.

Nisar's remaining team work: review the current canonical response adapters,
run the opt-in real gateway journey, review these future contract proposals,
then review Mussa's feature PR. No Nisar-owned backend changes were necessary
for the existing supported APIs. No Nisar authorship, independent human review,
or future contract agreement is implied by this AI-assisted handoff.

Acceptance limits: this Step 4 implementation does not complete Step 5–8,
human counterpart approval, production deployment, real scoring/training,
market validation, a cross-browser audit, or a manual screen-reader audit.
