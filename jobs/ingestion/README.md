# Step 3 public evidence ingestion

Nisar's scope: official API connectors -> M5 -> canonical IdeaCard -> PostgreSQL
knowledge schema -> exact overlapping chunks -> LSA embeddings -> Qdrant.
Mussa's M7 classification/trends/gaps are now implemented in the separate niche_analyst service; later agents remain unimplemented.
Source tags are retained as supplied; they are not M7 classifications. Unknown
customer/problem fields are explicitly unverified rather than invented.

## Source policy (checked 2026-11-30)

- Hacker News: [official Firebase API](https://github.com/HackerNews/API), public
  Show HN stories/items only. The API documents no current request limit; our
  own bound is 120 network requests/minute, including robots and retries. Retain
  item permalink and title/text; do not follow submitted external links.
- GitHub: [REST search](https://docs.github.com/en/rest/search/search),
  [API terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms).
  Only public repository name, description, topics, creation date, link and
  license identifier. No code, credentials or private endpoints. Anonymous
  requests use a conservative 6/minute and remain subject to the upstream hourly
  quota. Search is limited to 1000 results; stars sorting keeps paging stable.
- Stack Exchange is the third additional public source, using its
  [official questions API](https://api.stackexchange.com/docs/questions),
  [API terms](https://stackoverflow.com/legal/api-terms-of-use) and
  [throttles](https://api.stackexchange.com/docs/throttle). Keep question title,
  tags, permalink, publication date, public author attribution and content
  license; no question bodies, answers, emails or profiles are fetched. Return
  source/URL/attribution together when presenting content. Anonymous paging is
  capped at 25 pages. This source is metadata about developer problems, not a
  verified startup directory. Keep CC BY-SA attribution with exported records.

M5 checks robots before data requests. HN's *.json allow rules are supported.
GitHub's robots result is respected. Stack Exchange returns an explicit API
no_method error for /robots.txt: this exact missing-method response is treated
as absence, governed by published API terms. Explicit robots denials and all
other unexpected policy errors fail closed. No HTML site scraping is used.
M5 has bounded caching, per-domain rates, deadlines, retries/backoff and text
cleaning; fetched text remains untrusted. Limits are per process, so run one
live M5 worker. Kubernetes-only egress enforcement remains later delivery work.

## Run and restore

Use the existing .env, never commit it. Start only the live evidence overlay:

```text
docker compose -f docker-compose.yml -f docker-compose.evidence.yml --profile evidence up -d --build --wait tool-live knowledge-live
docker compose -f docker-compose.yml -f docker-compose.evidence.yml --profile evidence build ingest
docker compose -f docker-compose.yml -f docker-compose.evidence.yml --profile evidence run --rm ingest --source github --limit 150
docker compose -f docker-compose.yml -f docker-compose.evidence.yml --profile evidence run --rm ingest --source stackexchange --limit 1250
docker compose -f docker-compose.yml -f docker-compose.evidence.yml --profile evidence run --rm ingest --source hackernews --limit 200
```

Limits are maximum records/source, not promised counts; upstream deletions,
quotas, availability and deduplication can reduce results. Check the final
source/card counts against the 1500-card/three-source target. Never fabricate
missing data. The snapshot and count manifest stay under ignored data/local.
For a small smoke run use --source all --limit 3. To restore the saved snapshot
without upstream calls, run the same job with --restore. It validates models,
upserts idempotently, then republishes its Qdrant generation. Keep source
attribution with any shared snapshot; raw corpus files are not Git files.

Each successful source commits separately; a failed source is reported and the
job exits nonzero after preserving the remaining corpus. URL canonicalization
removes tracking fields, content hashes detect exact normalized duplicates,
and knowledge.origins preserves additional source records. Updated text replaces
its chunks; stable card_id#cN IDs always quote the current stored text. The
knowledge migration is independent of M2. No synthetic cards enter live jobs.
Snapshots are atomically replaced; source failure never deletes old cards.

Default Step 2 services remain mock/basic. The Step 2 runtime explicitly searches
synthetic-demo, preventing a live corpus from masquerading as its demo evidence.
For live retrieval, the internal knowledge-live service runs hybrid mode; it
has no public port. The original gateway is not extended into a finished product.

Tests: python -m pytest tests/test_evidence_pipeline.py eval/retrieval -q.
Set EVIDENCE_VECTOR_URL=http://127.0.0.1:6333 for the real Qdrant round-trip.


To verify the corpus-size gate and restore idempotence, build the latest ingest
image and run --restore --minimum-cards 1500. This exits nonzero unless at least
1500 real cards from three sources remain. Repeated restores never inflate the
card count. Collection/indexing failures exit nonzero and preserve earlier data.


M7 integration: source tags remain unchanged. Derived M7 labels are stored in a
separate table with a content hash and version; live retrieval can filter by
either valid derived niches or source tags. After new/changed card ingestion,
repeat POST /niches/analyze to refresh derived labels. Exact quote IDs use the
shared chunk function in shared/text.py. See the M7 README for joint acceptance.
