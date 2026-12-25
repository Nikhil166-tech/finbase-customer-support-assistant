import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Optional

import chromadb

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "finbase_knowledge_base"
CHUNKS_FILE = "chunks.json"
MANIFEST_FILE = "index_manifest.json"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


class VectorStoreService:
    """Manages persistent ChromaDB vectors alongside a chunk cache for BM25."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.store_dir = self.settings.resolved_vector_db_path
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_path = self.store_dir / CHUNKS_FILE
        self.manifest_path = self.store_dir / MANIFEST_FILE
        self._client: Optional[chromadb.PersistentClient] = None
        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            self._client = chromadb.PersistentClient(path=str(self.store_dir / "chroma"))
            self._collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
        return self._collection

    def load_manifest(self) -> dict[str, Any]:
        if not self.manifest_path.exists():
            return {}
        return json.loads(self.manifest_path.read_text(encoding="utf-8"))

    def save_manifest(self, manifest: dict[str, Any]) -> None:
        self.manifest_path.write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )

    def save_chunks(self, chunks: list[dict[str, Any]]) -> None:
        self.chunks_path.write_text(
            json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def load_chunks(self) -> list[dict[str, Any]]:
        if not self.chunks_path.exists():
            return []
        return json.loads(self.chunks_path.read_text(encoding="utf-8"))

    def indexed_count(self) -> int:
        try:
            return self.collection.count()
        except Exception:
            return 0

    def has_dense_vectors(self) -> bool:
        return self.indexed_count() > 0

    def upsert_document_chunks(
        self,
        source: str,
        chunks: list[dict[str, Any]],
        embeddings: list[list[float]],
    ) -> None:
        """Replaces existing vectors for a source PDF to prevent duplicate indexing."""
        if len(chunks) != len(embeddings):
            raise ValueError("Chunk count and embedding count must match.")

        existing = self.collection.get(where={"source": source})
        if existing and existing.get("ids"):
            self.collection.delete(ids=existing["ids"])
            logger.info("Removed %d stale vectors for %s", len(existing["ids"]), source)

        ids = [c["id"] for c in chunks]
        documents = [c["text"] for c in chunks]
        metadatas = [
            {
                "source": str(c["metadata"].get("source", "")),
                "category": str(c["metadata"].get("category", "")),
                "category_label": str(c["metadata"].get("category_label", "")),
                "page": int(c["metadata"].get("page", 1)),
                "section": str(c["metadata"].get("section", "General")),
                "policy_ref": str(c["metadata"].get("policy_ref") or ""),
                "effective_date": str(c["metadata"].get("effective_date") or ""),
            }
            for c in chunks
        ]

        self.collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        logger.info("Indexed %d dense vectors for %s", len(chunks), source)

    def search_dense(
        self,
        query_embedding: list[float],
        top_k: int = 10,
        category_filter: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        count = self.indexed_count()
        if count == 0:
            return []

        where = {"category": category_filter} if category_filter else None
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, count),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        hits: list[dict[str, Any]] = []
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for chunk_id, doc, meta, dist in zip(ids, docs, metas, distances):
            # Chroma cosine distance = 1 - cosine_similarity
            similarity = max(0.0, min(1.0, 1.0 - float(dist)))
            hits.append(
                {
                    "id": chunk_id,
                    "text": doc,
                    "metadata": meta,
                    "dense_score": similarity,
                }
            )
        return hits
