import argparse
import logging
from pathlib import Path

from app.config import get_settings
from app.services.chunking import chunk_document
from app.services.document_loader import load_all_pdfs
from app.services.embeddings import EmbeddingService
from app.services.vector_store import VectorStoreService, file_sha256

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def run_ingestion(bm25_only: bool = False, force: bool = False) -> dict:
    settings = get_settings()
    data_dir = settings.resolved_data_dir
    store = VectorStoreService(settings)
    embedder = EmbeddingService(settings)

    use_dense = (not bm25_only) and embedder.is_configured
    if not bm25_only and not embedder.is_configured:
        logger.warning(
            "GEMINI_API_KEY not set — building cleaned chunks for BM25 index only. "
            "Set GEMINI_API_KEY and re-run `python -m app.ingest` to build ChromaDB vectors."
        )

    docs = load_all_pdfs(data_dir)
    manifest = store.load_manifest()
    all_chunks: list[dict] = []
    totals = {
        "documents": len(docs),
        "chunks": 0,
        "rupee_fixes": 0,
        "raw_sections": 0,
        "deduped_sections": 0,
        "raw_faqs": 0,
        "deduped_faqs": 0,
        "dense_indexed_docs": 0,
    }

    for doc in docs:
        pdf_path = Path(doc["path"])
        doc_hash = file_sha256(pdf_path)
        source = doc["source"]

        chunks, stats = chunk_document(
            doc,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        all_chunks.extend(chunks)

        for key in (
            "rupee_fixes",
            "raw_sections",
            "deduped_sections",
            "raw_faqs",
            "deduped_faqs",
        ):
            totals[key] += stats[key]

        logger.info(
            "%s -> %d chunks (raw_sec=%d, deduped_sec=%d, raw_faq=%d, deduped_faq=%d, rupee_fixes=%d)",
            source,
            len(chunks),
            stats["raw_sections"],
            stats["deduped_sections"],
            stats["raw_faqs"],
            stats["deduped_faqs"],
            stats["rupee_fixes"],
        )

        prev_entry = manifest.get(source, {})
        existing_dense_count = 0
        if use_dense and not force:
            try:
                existing_dense_count = len(
                    store.collection.get(where={"source": source}, include=[])["ids"]
                )
            except Exception:
                existing_dense_count = 0

        already_in_chroma = (
            existing_dense_count == len(chunks)
            and prev_entry.get("sha256") == doc_hash
            and prev_entry.get("embedding_model") == settings.gemini_embedding_model
            and prev_entry.get("embedding_dim") == settings.embedding_dimension
        )

        needs_dense = use_dense and (force or not already_in_chroma)

        if needs_dense:
            texts = [c["text"] for c in chunks]
            vectors = embedder.embed_documents(texts)
            store.upsert_document_chunks(source, chunks, vectors)
            totals["dense_indexed_docs"] += 1
            dense_indexed = True
        else:
            dense_indexed = bool(already_in_chroma or prev_entry.get("dense_indexed", False))

        manifest[source] = {
            "sha256": doc_hash,
            "chunk_count": len(chunks),
            "embedding_model": settings.gemini_embedding_model,
            "embedding_dim": settings.embedding_dimension,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "dense_indexed": dense_indexed,
        }
        # Persist progress per PDF so an API error mid-run keeps prior work recorded.
        store.save_manifest(manifest)

    store.save_chunks(all_chunks)
    totals["chunks"] = len(all_chunks)

    logger.info("Ingestion complete: %s", totals)
    return totals


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest FinBase PDFs into vector store & BM25 cache.")
    parser.add_argument("--bm25-only", action="store_true", help="Skip Gemini embeddings and build BM25 chunk cache only.")
    parser.add_argument("--force", action="store_true", help="Re-embed all PDFs even if unchanged in manifest.")
    args = parser.parse_args()
    run_ingestion(bm25_only=args.bm25_only, force=args.force)


if __name__ == "__main__":
    main()
