import logging
import re
from typing import Any, Optional

from rank_bm25 import BM25Okapi

from app.config import Settings, get_settings
from app.services.embeddings import EmbeddingService
from app.services.vector_store import VectorStoreService

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9₹%+\.\-]+")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does",
    "for", "from", "get", "have", "how", "i", "if", "in", "is", "it", "me", "my",
    "of", "on", "or", "per", "the", "this", "to", "what", "when", "where", "which",
    "who", "will", "with", "would", "you", "your", "finbase", "any", "there", "much",
    "many", "tell", "about", "please", "offer", "provide", "available",
}

# Domain terms that indicate a query asks about a product/feature FinBase may NOT offer.
_UNSUPPORTED_CHECK_TERMS = {
    "home loan", "housing loan", "mortgage", "auto loan", "car loan", "bike loan",
    "education loan", "student loan", "gold loan", "business loan", "tractor",
    "agricultural farmland", "farmland", "cryptocurrency", "bitcoin", "ethereum",
    "crypto", "forex trading", "intraday", "options trading", "f&o", "margin trading",
    "demat", "life insurance", "health insurance", "motor insurance", "term plan",
    "credit score check", "locker facility", "safe deposit locker", "overdraft",
}


def tokenize(text: str) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    return [t.strip(".-") for t in tokens if len(t.strip(".-")) > 0]


def content_terms(text: str) -> set[str]:
    return {t for t in tokenize(text) if t not in _STOPWORDS and len(t) > 1}


class HybridRetriever:
    """Combines ChromaDB dense vector search and BM25 lexical search via RRF."""

    def __init__(
        self,
        vector_store: VectorStoreService,
        embedding_service: EmbeddingService,
        settings: Optional[Settings] = None,
    ):
        self.vector_store = vector_store
        self.embedding_service = embedding_service
        self.settings = settings or get_settings()
        self._chunks: list[dict[str, Any]] = []
        self._chunk_by_id: dict[str, dict[str, Any]] = {}
        self._bm25: Optional[BM25Okapi] = None
        self.reload()

    def reload(self) -> None:
        self._chunks = self.vector_store.load_chunks()
        self._chunk_by_id = {c["id"]: c for c in self._chunks}
        if self._chunks:
            corpus = [tokenize(c["text"]) for c in self._chunks]
            self._bm25 = BM25Okapi(corpus)
            logger.info("BM25 index loaded with %d chunks", len(self._chunks))
        else:
            self._bm25 = None

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    @property
    def document_count(self) -> int:
        return len({c["metadata"].get("source") for c in self._chunks})

    @property
    def active_mode(self) -> str:
        if self.embedding_service.is_configured and self.vector_store.has_dense_vectors():
            return "hybrid"
        return "bm25"

    def _search_bm25(
        self,
        query: str,
        top_k: int,
        category_filter: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        if not self._bm25 or not self._chunks:
            return []

        tokens = [t for t in tokenize(query) if t not in _STOPWORDS] or tokenize(query)
        raw_scores = self._bm25.get_scores(tokens)
        max_score = float(max(raw_scores)) if len(raw_scores) else 0.0

        ranked_indices = sorted(
            range(len(raw_scores)), key=lambda i: raw_scores[i], reverse=True
        )
        hits: list[dict[str, Any]] = []
        for idx in ranked_indices:
            score = float(raw_scores[idx])
            if score <= 0:
                break
            chunk = self._chunks[idx]
            if category_filter and chunk["metadata"].get("category") != category_filter:
                continue
            norm_score = (score / max_score) if max_score > 0 else 0.0
            hits.append(
                {
                    "id": chunk["id"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"],
                    "bm25_raw": score,
                    "bm25_score": norm_score,
                }
            )
            if len(hits) >= top_k:
                break
        return hits

    def _matched_unsupported_terms(self, query: str) -> list[str]:
        q_lower = query.lower()
        return [term for term in _UNSUPPORTED_CHECK_TERMS if term in q_lower]

    def _has_explicit_exclusion_evidence(
        self, unsupported_terms: list[str], results: list[dict[str, Any]]
    ) -> bool:
        """True only when a retrieved policy chunk explicitly discusses the queried excluded product."""
        for r in results:
            sec = r["metadata"].get("section", "").lower()
            txt = r["text"].lower()
            is_exclusion_chunk = "exclusions" in sec or "prohibited" in sec or "does not" in txt
            if is_exclusion_chunk and any(term in txt for term in unsupported_terms):
                return True
        return False

    def _keyword_coverage(self, query: str, text: str) -> float:
        q_terms = content_terms(query)
        if not q_terms:
            return 0.0
        doc_terms = content_terms(text)
        matched = sum(
            1 for qt in q_terms if qt in doc_terms or any(qt in dt for dt in doc_terms if len(qt) >= 4)
        )
        return matched / len(q_terms)

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        category_filter: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> dict[str, Any]:
        k = top_k or self.settings.top_k
        chosen_mode = mode or self.active_mode
        if chosen_mode in ("hybrid", "dense") and not (
            self.embedding_service.is_configured and self.vector_store.has_dense_vectors()
        ):
            chosen_mode = "bm25"

        dense_hits: list[dict[str, Any]] = []
        bm25_hits: list[dict[str, Any]] = []

        if chosen_mode in ("hybrid", "dense"):
            try:
                q_vec = self.embedding_service.embed_query(query)
                dense_hits = self.vector_store.search_dense(
                    q_vec,
                    top_k=self.settings.dense_candidates,
                    category_filter=category_filter,
                )
            except Exception as exc:
                logger.warning("Dense search failed, falling back to BM25: %s", exc)
                chosen_mode = "bm25"

        if chosen_mode in ("hybrid", "bm25"):
            bm25_hits = self._search_bm25(
                query,
                top_k=self.settings.bm25_candidates,
                category_filter=category_filter,
            )

        # Reciprocal Rank Fusion (RRF) merges heterogeneous dense + lexical rankings
        rrf_k = self.settings.rrf_k
        fused: dict[str, dict[str, Any]] = {}

        for rank, item in enumerate(dense_hits, start=1):
            cid = item["id"]
            fused.setdefault(
                cid,
                {
                    "id": cid,
                    "text": item["text"],
                    "metadata": item["metadata"],
                    "rrf": 0.0,
                    "dense_score": None,
                    "bm25_score": None,
                    "bm25_raw": 0.0,
                    "channels": set(),
                },
            )
            fused[cid]["rrf"] += 1.0 / (rrf_k + rank)
            fused[cid]["dense_score"] = item["dense_score"]
            fused[cid]["channels"].add("dense")

        for rank, item in enumerate(bm25_hits, start=1):
            cid = item["id"]
            fused.setdefault(
                cid,
                {
                    "id": cid,
                    "text": item["text"],
                    "metadata": item["metadata"],
                    "rrf": 0.0,
                    "dense_score": None,
                    "bm25_score": None,
                    "bm25_raw": 0.0,
                    "channels": set(),
                },
            )
            fused[cid]["rrf"] += 1.0 / (rrf_k + rank)
            fused[cid]["bm25_score"] = item["bm25_score"]
            fused[cid]["bm25_raw"] = item["bm25_raw"]
            fused[cid]["channels"].add("bm25")

        ranked = sorted(fused.values(), key=lambda x: x["rrf"], reverse=True)[:k]

        results: list[dict[str, Any]] = []
        for entry in ranked:
            channels = entry["channels"]
            channel = "hybrid" if len(channels) > 1 else next(iter(channels))
            coverage = self._keyword_coverage(query, entry["text"])

            if entry["dense_score"] is not None and entry["bm25_score"] is not None:
                relevance = 0.65 * entry["dense_score"] + 0.35 * entry["bm25_score"]
            elif entry["dense_score"] is not None:
                relevance = entry["dense_score"]
            else:
                # Calibrated lexical confidence combining BM25 raw strength + term coverage
                raw_factor = min(1.0, entry["bm25_raw"] / 10.0)
                relevance = 0.55 * coverage + 0.45 * raw_factor

            results.append(
                {
                    "id": entry["id"],
                    "text": entry["text"],
                    "metadata": entry["metadata"],
                    "relevance_score": round(max(0.0, min(1.0, relevance)), 4),
                    "dense_score": entry["dense_score"],
                    "bm25_raw": round(entry["bm25_raw"], 3),
                    "keyword_coverage": round(coverage, 3),
                    "retrieval_channel": channel,
                }
            )

        best_score = max((r["relevance_score"] for r in results), default=0.0)
        best_coverage = max((r["keyword_coverage"] for r in results), default=0.0)

        # Conservative safeguard for queries with missing knowledge or explicit exclusions.
        # Explicit exclusions present in sample_1.pdf Section 22 (crypto/farmland/intraday)
        # pass through only when the chunk explicitly names the excluded product.
        unsupported_terms = self._matched_unsupported_terms(query)
        has_exclusion_evidence = (
            self._has_explicit_exclusion_evidence(unsupported_terms, results)
            if unsupported_terms
            else False
        )
        insufficient = (
            not results
            or best_score < self.settings.min_relevance_score
            or (
                chosen_mode == "bm25"
                and best_coverage < 0.25
                and max((r["bm25_raw"] for r in results), default=0.0) < 4.5
            )
            or (bool(unsupported_terms) and not has_exclusion_evidence)
        )

        return {
            "chunks": results,
            "mode": chosen_mode,
            "confidence": round(best_score, 4),
            "insufficient_context": insufficient,
        }
