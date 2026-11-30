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
