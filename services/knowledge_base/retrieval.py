"""BM25 + corpus-trained LSA, reciprocal-rank fusion and deterministic reranking."""

import hashlib
import math
import re
from collections import Counter
from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import httpx
from sklearn.decomposition import TruncatedSVD  # type: ignore[import-untyped]
from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore[import-untyped]
from sklearn.preprocessing import normalize  # type: ignore[import-untyped]

from shared.evidence import EvidenceItem, IdeaCard, SearchRequest, SearchResponse


def tokens(text: str) -> list[str]:
    return re.findall(r"\b\w{2,}\b", text.casefold())


def chunks(text: str, size: int = 180, overlap: int = 30) -> list[str]:
    # Word offsets retain exact source substrings, including original whitespace.
    offsets = list(re.finditer(r"\S+", text))
    return [
        text[offsets[i].start() : offsets[min(i + size, len(offsets)) - 1].end()]
        for i in range(0, len(offsets), size - overlap)
    ]


class HybridIndex:
    def __init__(self, cards: list[IdeaCard]) -> None:
        self.rows = [
            (card, f"{card.id}#c{i}", quote)
            for card in sorted(cards, key=lambda c: c.id)
            for i, quote in enumerate(chunks(card.text))
        ]
        if not self.rows:
            raise ValueError("Cannot index an empty corpus")
        self.documents = [tokens(c.name + " " + q) for c, _, q in self.rows]
        self.counts = [Counter(doc) for doc in self.documents]
        self.df: Counter[str] = Counter()
        for doc in self.documents:
            self.df.update(set(doc))
        self.avg = sum(map(len, self.documents)) / len(self.documents)
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2), max_features=20000, sublinear_tf=True, strip_accents="unicode"
        )
        matrix = self.vectorizer.fit_transform([" ".join(doc) for doc in self.documents])
        self.svd: Any = None
        if min(matrix.shape) > 2:
            self.svd = TruncatedSVD(n_components=min(96, min(matrix.shape) - 1), random_state=42)
            dense = self.svd.fit_transform(matrix)
        else:
            dense = matrix.toarray()
        self.vectors = normalize(dense)
        signature = "\n".join(
            c.model_dump_json(exclude={"fetched_at"}) + key + q for c, key, q in self.rows
        )
        self.collection = "cards_lsa_v1_" + hashlib.sha256(signature.encode()).hexdigest()[:20]

    def embed(self, query: str) -> Any:
        matrix = self.vectorizer.transform([query])
        return normalize(self.svd.transform(matrix) if self.svd is not None else matrix.toarray())

    def publish(self, client: httpx.Client) -> None:
        response = client.get(f"/collections/{self.collection}")
        if response.status_code == 200:
            if response.json()["result"]["points_count"] == len(self.rows):
                return
            client.delete(f"/collections/{self.collection}").raise_for_status()
            response = httpx.Response(404)
        if response.status_code != 404:
            response.raise_for_status()
        client.put(
            f"/collections/{self.collection}",
            json={"vectors": {"size": int(self.vectors.shape[1]), "distance": "Cosine"}},
        ).raise_for_status()
        for start in range(0, len(self.rows), 100):
            points = [
                {
                    "id": str(uuid5(NAMESPACE_URL, key)),
                    "vector": self.vectors[i].tolist(),
                    "payload": {
                        "evidence_id": key,
                        "source": c.source,
                        "niche": c.niche_tags,
                        "date": c.published_at.toordinal(),
                    },
                }
                for i, (c, key, _) in enumerate(self.rows[start : start + 100], start)
            ]
            client.put(
                f"/collections/{self.collection}/points?wait=true", json={"points": points}
            ).raise_for_status()
        # The collection is published only after every batch succeeds. On a failed
        # batch delete this partial generation so a retry cannot reuse it.

    def search(
        self, query: SearchRequest, client: httpx.Client | None = None, strategy: str = "hybrid"
    ) -> SearchResponse:
        eligible = [
            i
            for i, (c, _, _) in enumerate(self.rows)
            if (not query.source or c.source == query.source)
            and (not query.niche or query.niche in c.niche_tags)
            and (not query.since or c.published_at >= query.since)
        ]
        if not eligible:
            return SearchResponse(items=[], method="bm25_lsa_rrf_rerank_v1")
        words = set(tokens(query.query))
        bm25: dict[int, float] = {}
        for i in eligible:
            counts = self.counts[i]
            bm25[i] = sum(
                math.log(1 + (len(self.rows) - self.df[w] + 0.5) / (self.df[w] + 0.5))
                * counts[w]
                * 2.2
                / (counts[w] + 1.2 * (0.25 + 0.75 * len(self.documents[i]) / self.avg))
                for w in words
                if counts[w]
            )
        keyword = sorted((i for i in eligible if bm25[i] > 0), key=lambda i: (-bm25[i], i))[:60]
        vector = self.embed(query.query)
        if client is None:
            scores = (self.vectors @ vector.T).ravel()
            dense = sorted(
                (i for i in eligible if scores[i] > 0.05), key=lambda i: (-float(scores[i]), i)
            )[:60]
        else:
            filters: list[dict[str, Any]] = []
            if query.source:
                filters.append({"key": "source", "match": {"value": query.source}})
            if query.niche:
                filters.append({"key": "niche", "match": {"value": query.niche}})
            if query.since:
                filters.append({"key": "date", "range": {"gte": query.since.toordinal()}})
            response = client.post(
                f"/collections/{self.collection}/points/query",
                json={
                    "query": vector[0].tolist(),
                    "limit": 60,
                    "with_payload": True,
                    "filter": {"must": filters},
                    "score_threshold": 0.05,
                },
            )
            response.raise_for_status()
            lookup = {key: i for i, (_, key, _) in enumerate(self.rows)}
            allowed = set(eligible)
            dense = [
                lookup[p["payload"]["evidence_id"]]
                for p in response.json()["result"]["points"]
                if p["payload"]["evidence_id"] in lookup
                and lookup[p["payload"]["evidence_id"]] in allowed
            ]
        fused: dict[int, float] = {}
        rankings = (
            (keyword,)
            if strategy == "keyword"
            else (dense,)
            if strategy == "vector"
            else (keyword, dense)
        )
        for ranking in rankings:
            for rank, i in enumerate(ranking):
                fused[i] = fused.get(i, 0) + 1 / (60 + rank + 1)

        # Small transparent reranker: phrase + query-token coverage, then fused
        # rank. No unsupported claim of a neural cross-encoder.
        def relevance(i: int) -> tuple[float, float, str]:
            text = self.rows[i][2].casefold()
            coverage = len(words & set(self.documents[i])) / max(1, len(words))
            return (coverage + 0.2 * (query.query.casefold() in text), fused[i], self.rows[i][1])

        ordered = sorted(fused, key=relevance, reverse=True)
        found: list[EvidenceItem] = []
        seen: set[str] = set()
        for i in ordered:
            c, key, quote = self.rows[i]
            if c.id in seen:
                continue
            seen.add(c.id)
            found.append(
                EvidenceItem(
                    evidence_id=key,
                    card_id=c.id,
                    quote=quote,
                    source=c.source,
                    url=c.url,
                    retrieved_at=datetime.now(UTC),
                    synthetic=c.synthetic,
                )
            )
            if len(found) >= query.limit:
                break
        return SearchResponse(items=found, method="bm25_lsa_rrf_rerank_v1")
