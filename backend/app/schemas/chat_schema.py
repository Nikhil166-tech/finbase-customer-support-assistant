from typing import Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    conversation_id: Optional[str] = Field(default="default", max_length=128)
    category_filter: Optional[str] = Field(default=None, max_length=64)
    top_k: Optional[int] = Field(default=None, ge=1, le=10)


class SourceCitation(BaseModel):
    document: str
    category: str
    category_label: str
    page: int
    section: str
    policy_ref: Optional[str] = None
    excerpt: str
    relevance_score: float
    retrieval_channel: str  # "hybrid", "dense", or "bm25"


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceCitation]
    grounded: bool
    abstained: bool = False
    conversation_id: str
    rewritten_query: Optional[str] = None
    retrieval_mode: str
    confidence: float
    cache_hit: bool = False
    latency_ms: float


class HealthResponse(BaseModel):
    status: str
    indexed_chunks: int
    indexed_documents: int
    retrieval_mode: str
    gemini_configured: bool
    embedding_model: str
    llm_model: str
    cache_stats: dict


class ResetSessionRequest(BaseModel):
    conversation_id: str = Field(..., min_length=1, max_length=128)
