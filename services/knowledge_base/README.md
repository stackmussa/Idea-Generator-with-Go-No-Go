# M6 Knowledge Base foundation
Nisar Step 2 / IG-07. Shared evidence/card/search types live in shared/evidence.py,
matching the guide fields with an explicit synthetic marker for demo records.
SQLAlchemy storage is in its own knowledge schema; M2 tables and migrations are
unchanged. Run python -m alembic -c services/knowledge_base/alembic.ini upgrade head
with POSTGRES_HOST/PORT/USER/PASSWORD/DB configured, then start the FastAPI app.

POST /search accepts query, source/niche/since filters and limit 1-20. The initial
implementation performs bounded basic lexical matching on at most 1000 cards,
with stable ID ties. It returns exact stored quotes and real card IDs from that
corpus. This is not hybrid search, reranking, chunking, embeddings or ingestion.
The storage/retrieval boundary is CardRepository; PostgresCards supplies it.

/health is process liveness; /ready checks the actual card table and Qdrant
(VECTOR_STORE_URL, default http://qdrant:6333). Qdrant is an integration boundary
only: no vector collection or embedding dimension is guessed at this stage.
The lexical search does not pretend to use a vector score. Initial migration
is explicit; app startup never silently creates tables. No public card-write
route is exposed yet. An explicit seed_demo command writes one synthetic demo
card idempotently for Step 2 integration; it collects no internet data and does
not contribute toward the 1500-card course requirement.

python -m pytest tests/test_knowledge_base.py -q verifies storage, attribution,
filters and vector dependency readiness. Production-target integration is tested
through the Step 2 Compose flow. Later data collection/security/retrieval stages
remain pending; no claims of retrieval quality or collection counts are made.


## Step 3 hybrid mode

KNOWLEDGE_SEARCH_MODE=hybrid selects services/knowledge_base/retrieval.py; basic
remains the default for Step 2 compatibility. See jobs/ingestion/README.md for
collection/restore commands and docs/decisions/004.md for the embedding choice.
Canonical shared SearchRequest/Response and EvidenceItem formats are unchanged.
Hybrid uses the complete stored corpus, BM25 keyword candidates, normalized
corpus-trained LSA vectors in Qdrant, reciprocal rank fusion (60 per branch),
and phrase/token-coverage reranking. Source/date/niche filters apply to both
branches before selection. Results are unique by card, keep stable chunk IDs,
and quote exact source substrings. Empty/unknown queries can return no hits.
No neural reranker or external embedding API is claimed.

Model dimension is min(96, corpus rank minus one); tiny corpora use normalized
TF-IDF directly. Both encoding parameters and the canonical corpus content
identify a Qdrant collection generation. Corpus changes rebuild the encoder and
index together; failed partial builds are rebuilt before reuse. The in-process
index cache is bounded to one generation. Old generations are retained, so
operators should remove unused collections deliberately when appropriate.

/health is process liveness. /ready checks SQL and vector-store readiness, not
retrieval quality. GET /stats reports live/synthetic counts, source coverage,
latest fetch and a 90-day freshness count. Index build/search failure returns
503, never a fabricated hit. knowledge-live needs up to 768 MiB; stop Minikube
on this laptop while using Compose. The migration adds origins/chunks only in
the knowledge schema, preserving M2's tables and migration history.


M7's additive boundary is GET /cards (bounded non-synthetic pages with corpus
revision) and POST /classifications (complete versioned assignments guarded by
revision/content hashes). Migration 0003_labels adds knowledge.classifications
only. The internal API is not host-published. Source tags stay in canonical
cards; current derived labels are joined into search metadata. Stale card hashes
or rule versions are ignored, so re-run M7 after changing the corpus. Both lexical
and hybrid niche filters honor these labels. Tests cover stale writes, stale
label exclusion and exact citation reuse. See services/niche_analyst/README.md.
