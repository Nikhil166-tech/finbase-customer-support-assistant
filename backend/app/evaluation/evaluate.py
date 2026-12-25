import argparse
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.services.embeddings import EmbeddingService
from app.services.llm_service import LLMService
from app.services.retriever import HybridRetriever
from app.services.vector_store import VectorStoreService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS_PATH = EVAL_DIR / "test_questions.json"
RESULTS_PATH = EVAL_DIR / "results.json"


def _evaluate_mode(
    retriever: HybridRetriever,
    questions: list[dict[str, Any]],
    mode: str,
    top_k: int,
    llm: LLMService | None = None,
    run_llm: bool = False,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    answerable_count = 0
    unanswerable_count = 0
    hit_sum = 0.0
    precision_sum = 0.0
    recall_sum = 0.0
    mrr_sum = 0.0
    fact_acc_sum = 0.0
    abstain_correct = 0

    for item in questions:
        q = item["question"]
        expected_sources = item.get("expected_sources", [])
        expected_facts = item.get("expected_facts", [])
        is_unanswerable = item["type"] == "unanswerable" or not expected_sources

        ret = retriever.retrieve(q, top_k=top_k, mode=mode)
        chunks = ret["chunks"]
        retrieved_sources = [c["metadata"].get("source", "") for c in chunks]
        abstained = bool(ret["insufficient_context"])

        if is_unanswerable:
            unanswerable_count += 1
            if run_llm and llm and llm.is_configured and not abstained:
                answer_text = llm.generate_answer(q, chunks)
                low = answer_text.lower()
                if any(p in low for p in ("couldn't find", "not available", "unavailable", "does not provide", "do not have")):
                    abstained = True
            passed = abstained
            if passed:
                abstain_correct += 1
            results.append(
                {
                    "id": item["id"],
                    "type": item["type"],
                    "question": q,
                    "expected_sources": [],
                    "retrieved_sources": retrieved_sources,
                    "expected_facts": [],
                    "matched_facts": [],
                    "abstained": abstained,
                    "confidence": ret["confidence"],
                    "passed": passed,
                }
            )
            continue

        answerable_count += 1
        expected_set = set(expected_sources)
        relevant_hits = [1 if s in expected_set else 0 for s in retrieved_sources]
        hit = 1.0 if any(relevant_hits) else 0.0
        precision = sum(relevant_hits) / len(retrieved_sources) if retrieved_sources else 0.0
        found_docs = set(retrieved_sources) & expected_set
        recall = len(found_docs) / len(expected_set) if expected_set else 0.0

        rr = 0.0
        for rank, rel in enumerate(relevant_hits, start=1):
            if rel == 1:
                rr = 1.0 / rank
                break

        hit_sum += hit
        precision_sum += precision
        recall_sum += recall
        mrr_sum += rr

        combined_text = " ".join(c["text"] for c in chunks).lower()
        if run_llm and llm and llm.is_configured and not abstained:
            generated = llm.generate_answer(q, chunks)
            check_text = generated.lower()
        else:
            check_text = combined_text

        matched_facts = [fact for fact in expected_facts if fact.lower() in check_text]
        fact_ratio = len(matched_facts) / len(expected_facts) if expected_facts else 1.0
        fact_acc_sum += fact_ratio

        passed = (hit == 1.0) and (not abstained) and (fact_ratio >= 0.6)
        results.append(
            {
                "id": item["id"],
                "type": item["type"],
                "question": q,
                "expected_sources": expected_sources,
                "retrieved_sources": retrieved_sources,
                "expected_facts": expected_facts,
                "matched_facts": matched_facts,
                "abstained": abstained,
                "confidence": ret["confidence"],
                "passed": passed,
            }
        )

    summary = {
        "hit_rate_at_k": round(hit_sum / answerable_count, 4) if answerable_count else 0.0,
        "precision_at_k": round(precision_sum / answerable_count, 4) if answerable_count else 0.0,
        "recall_at_k": round(recall_sum / answerable_count, 4) if answerable_count else 0.0,
        "mrr": round(mrr_sum / answerable_count, 4) if answerable_count else 0.0,
        "answer_keyword_accuracy": round(fact_acc_sum / answerable_count, 4) if answerable_count else 0.0,
        "abstention_accuracy": round(abstain_correct / unanswerable_count, 4) if unanswerable_count else 0.0,
        "pass_rate": round(sum(1 for r in results if r["passed"]) / len(results), 4) if results else 0.0,
    }
    return {"summary": summary, "results": results}


def run_evaluation(run_llm: bool = False) -> dict[str, Any]:
    settings = get_settings()
    store = VectorStoreService(settings)
    embedder = EmbeddingService(settings)
    llm = LLMService(settings)
    retriever = HybridRetriever(store, embedder, settings)

    if retriever.chunk_count == 0:
        raise RuntimeError("No indexed chunks found. Run `python -m app.ingest` first.")

    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    has_dense = embedder.is_configured and store.has_dense_vectors()

    comparisons: list[dict[str, Any]] = []
    configs: list[tuple[str, str, int]] = [
        ("BM25 (Top-3)", "bm25", 3),
        ("BM25 (Top-5)", "bm25", 5),
        ("BM25 (Top-7)", "bm25", 7),
    ]
    if has_dense:
        configs.extend(
            [
                ("Dense ChromaDB (Top-5)", "dense", 5),
                ("Hybrid RRF (Top-5)", "hybrid", 5),
            ]
        )

    best_mode = "hybrid" if has_dense else "bm25"
    best_top_k = 5
    primary_eval: dict[str, Any] | None = None

    for name, mode, k in configs:
        use_llm_here = run_llm and mode == best_mode and k == best_top_k
        logger.info("Evaluating config: %s (run_llm=%s)", name, use_llm_here)
        out = _evaluate_mode(retriever, questions, mode=mode, top_k=k, llm=llm, run_llm=use_llm_here)
        s = out["summary"]
        comparisons.append(
            {
                "name": name,
                "mode": mode,
                "top_k": k,
                **s,
            }
        )
        if mode == best_mode and k == best_top_k:
            primary_eval = out

    assert primary_eval is not None
    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "mode": best_mode,
        "top_k": best_top_k,
        "llm_evaluated": bool(run_llm and llm.is_configured),
        "total_questions": len(questions),
        "indexed_chunks": retriever.chunk_count,
        "summary": primary_eval["summary"],
        "config_comparison": comparisons,
        "results": primary_eval["results"],
    }

    RESULTS_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Saved evaluation report to %s", RESULTS_PATH)
    logger.info("Primary summary (%s, Top-%d): %s", best_mode, best_top_k, report["summary"])
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate FinBase RAG retrieval and answer accuracy.")
    parser.add_argument(
        "--with-llm",
        action="store_true",
        help="Also generate and score full Gemini answers (requires GEMINI_API_KEY).",
    )
    args = parser.parse_args()
    run_evaluation(run_llm=args.with_llm)


if __name__ == "__main__":
    main()
