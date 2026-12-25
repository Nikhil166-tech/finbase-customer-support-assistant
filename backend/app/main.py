from contextlib import asynccontextmanager
import json
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.ingest import run_ingestion
from app.routes.chat import router as chat_router
from app.schemas.chat_schema import HealthResponse
from app.services.cache import TTLCache
from app.services.embeddings import EmbeddingService
from app.services.llm_service import LLMService
from app.services.memory import ConversationMemory
from app.services.retriever import HybridRetriever
from app.services.vector_store import VectorStoreService

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

EVAL_RESULTS_PATH = Path(__file__).resolve().parent / "evaluation" / "results.json"


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = VectorStoreService(settings)
    embedder = EmbeddingService(settings)
    llm = LLMService(settings)

    # Auto-build the chunk cache on fresh ephemeral deploys (e.g., Render free tier)
    if not store.load_chunks() and settings.resolved_data_dir.exists():
        logger.info("No local index found — running startup ingestion.")
        try:
            run_ingestion(bm25_only=not embedder.is_configured)
        except Exception as exc:
            logger.exception("Startup ingestion failed: %s", exc)

    retriever = HybridRetriever(store, embedder, settings)
    app.state.vector_store = store
    app.state.embedder = embedder
    app.state.retriever = retriever
    app.state.llm = llm
    app.state.memory = ConversationMemory(max_turns=6)
    app.state.cache = TTLCache(
        max_size=settings.cache_max_size,
        ttl_seconds=settings.cache_ttl_seconds,
    )
    logger.info(
        "FinBase API ready | chunks=%d | docs=%d | mode=%s | gemini_configured=%s",
        retriever.chunk_count,
        retriever.document_count,
        retriever.active_mode,
        llm.is_configured,
    )
    yield


app = FastAPI(
    title="FinBase Customer Support Assistant API",
    description="RAG-powered customer support API grounded in FinBase financial policy PDFs.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)


@app.get("/")
def home() -> dict[str, str]:
    return {
        "service": "FinBase Customer Support Assistant API",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    retriever = app.state.retriever
    return HealthResponse(
        status="ok",
        indexed_chunks=retriever.chunk_count,
        indexed_documents=retriever.document_count,
        retrieval_mode=retriever.active_mode,
        gemini_configured=app.state.llm.is_configured,
        embedding_model=settings.gemini_embedding_model,
        llm_model=settings.gemini_model,
        cache_stats=app.state.cache.stats(),
    )


@app.get("/api/evaluation")
def get_evaluation() -> dict:
    if not EVAL_RESULTS_PATH.exists():
        return {"available": False, "message": "No evaluation report generated yet."}
    data = json.loads(EVAL_RESULTS_PATH.read_text(encoding="utf-8"))
    data["available"] = True
    return data
