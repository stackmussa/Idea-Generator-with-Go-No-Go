# M7 niche and trend analyst (Mussa, Step 3)

M7 reads canonical cards from M6 over bounded internal HTTP. It makes no public
internet requests. POST /analyze accepts NicheRequest: optional as_of (UTC date,
2000-2100), months (6-36, default 12), source, and one named niche filter. The
response NicheAnalysis contains the corpus revision, stable analysis_id, named
niches, member IDs, monthly counts/source breakdowns, slope, trend status and
cited gap candidates. Shared code is shared/niches.py; original card/evidence
contracts remain unchanged. This is not M8 ideation or an M11 verdict engine.

## Classification and trend semantics

m7-rules-v1.1 uses an explainable multi-label vocabulary of education, developer
tools, automation, privacy/security, analytics, productivity, accessibility and
commerce. The three highest matching distinct-keyword counts win; ties use niche
ID. Language/tool tags such as Python, C++, JavaScript and Git are recognized.
No match means unclassified; no classifier probability is invented. Rules are in
analysis.py and must be versioned when changed. Counts can overlap across niches.

Monthly publication counts cover complete calendar months preceding as_of,
including zero observations. Ordinary least-squares slope is counts/month.
Equal last-three vs previous-three month counts determine a label only if both
windows have >=3 records and at least three of those six months are occupied:

- rising: growth >=25%.
- saturated: >=30 recent records and growth <=10%; a density/plateau proxy.
- flat: otherwise, including decline without a high-density signal.
- insufficient_data: coverage gate failed; growth is null if baseline is zero.

This sampled corpus mixes repository creation, HN submission and question dates,
not verified product launches. Zero means unobserved, not no activity. Sources
were sampled differently and are historically uneven; these labels are corpus
observations, not market forecasts or validated market saturation. The current
real snapshot correctly abstains on all niche trend labels. Tests exercise the
rising/flat/saturated paths using controlled histories rather than forcing them
onto inadequate real data.

Gaps require an explicit need phrase in source text (performance, cost, offline,
integration, accessibility or privacy), with exact card_id#cN quotes. Attribution
text and low counts alone never create a gap. One matching card is a single
observation; >=2 distinct cards is recurring. These are investigation candidates,
not verified unmet demand or generated business ideas. Empty gaps are valid.

## Storage and shared retrieval integration

M7 owns niche_analysis.analyses/niches/memberships/monthly_stats and an independent
Alembic version table. Migration never modifies M2/public tables. Analysis identity
includes rule version, corpus revision, as_of, months and filters. Repeating an
identical request reuses the saved result and never duplicates memberships.

M6 GET /cards pages at most 200 non-synthetic cards with a full corpus revision;
M7 rejects changed/truncated/duplicate pages and bounds a run to 20000 cards and
15 seconds. M6 POST /classifications accepts complete, unique, versioned labels
only against the same source/corpus revision and content hashes. Stale writes
return 409; the caller gets a safe retryable 503. Labels live separately in
knowledge.classifications, preserving source tags and text. M6 joins only labels
matching the current rule version and card content hash when filtering retrieval.
The shared exact chunk function ensures index and M7 citation IDs agree.

M7 /health checks the process; /ready checks M6 card access and its own SQL table.
Failures return standard safe errors, never invented analyses. NICHE_SERVICE_URL
configures M1; KNOWLEDGE_SERVICE_URL and POSTGRES_* configure M7. M1 exposes
POST /niches/analyze behind existing M2 bearer authentication and a saved profile;
tokens are not forwarded to M7. Internal card/classification endpoints must not
be exposed directly. Final service-auth/network-policy enforcement is later work.

## Run and verify

```text
docker compose -f docker-compose.yml -f docker-compose.evidence.yml --profile step2 --profile evidence up -d --build --wait gateway orchestrator niche-analyst
```

Compose applies the knowledge classification migration and M7's independent
migration before starting services. Only the existing gateway exposes a host API
port. Register, log in, PUT /profile, then POST /niches/analyze with the bearer:
{"as_of":"2026-12-01","months":12}. Narrow with source or niche as needed. This
runs on the existing collected corpus; no fresh collection is triggered.

python -m pytest tests/test_niche_analyst.py tests/test_niche_gateway.py -q runs
unit/contract tests. For actual joint acceptance set NICHE_GATEWAY_URL and the
existing TEST_DATABASE_URL, then run tests/test_step3_stack.py. Set
STEP3_REAL_CORPUS=1 to require at least 1500 real cards and three sources, verify
all group membership/monthly counts/citations against SQL, and check repeatability.
Without that flag, CI uses isolated, clearly labelled test records and cleans
only those records. Full regression also retains M1/M2 and Step 2 mock checks.
