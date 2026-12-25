import json
import logging
import time
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.config import Settings, get_settings
from app.schemas.chat_schema import (
    ChatRequest,
    ChatResponse,
    ResetSessionRequest,
    SourceCitation,
)
from app.services.llm_service import ABSTENTION_MESSAGE

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])


def _build_citations(chunks: list[dict[str, Any]]) -> list[SourceCitation]:
    """Constructs source citations strictly from retrieved chunk metadata."""
    citations: list[SourceCitation] = []
    for chunk in chunks:
        meta = chunk["metadata"]
        body = chunk["text"]
        # Strip the prepended [Category | Section] header for a cleaner UI snippet
        if body.startswith("[") and "]\n" in body:
            body = body.split("]\n", 1)[1]
        excerpt = body.strip()[:260]
        if len(body.strip()) > 260:
            excerpt += "…"

        citations.append(
            SourceCitation(
                document=meta.get("source", ""),
                category=meta.get("category", ""),
                category_label=meta.get("category_label", ""),
                page=int(meta.get("page", 1)),
                section=meta.get("section", "General"),
                policy_ref=meta.get("policy_ref") or None,
                excerpt=excerpt,
                relevance_score=float(chunk.get("relevance_score", 0.0)),
                retrieval_channel=chunk.get("retrieval_channel", "bm25"),
            )
        )
    return citations


def _cache_key(query: str, category_filter: Optional[str], top_k: int) -> str:
    return f"{query.strip().lower()}|{category_filter or ''}|{top_k}"


def _prepare_rag(
    req: ChatRequest,
    request: Request,
    settings: Settings,
) -> dict[str, Any]:
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    app_state = request.app.state
    retriever = app_state.retriever
    llm = app_state.llm
    memory = app_state.memory
    cache = app_state.cache

    conv_id = req.conversation_id or "default"
    history = memory.get_history(conv_id)
    rewritten_query: Optional[str] = None
    search_query = question

    if history and llm.is_configured:
        candidate = llm.rewrite_query(question, history)
        if candidate.strip().lower() != question.lower():
            rewritten_query = candidate.strip()
            search_query = rewritten_query

    top_k = req.top_k or settings.top_k
    ckey = _cache_key(search_query, req.category_filter, top_k)
    cached = cache.get(ckey)
    if cached is not None:
        return {
            "question": question,
            "conv_id": conv_id,
            "rewritten_query": rewritten_query,
            "cache_key": ckey,
            "cached": cached,
        }

    retrieval = retriever.retrieve(
        search_query,
        top_k=top_k,
        category_filter=req.category_filter,
    )
    chunks = retrieval["chunks"]
    citations = _build_citations(chunks)

    return {
        "question": question,
        "search_query": search_query,
        "conv_id": conv_id,
        "rewritten_query": rewritten_query,
        "cache_key": ckey,
        "cached": None,
        "retrieval": retrieval,
        "chunks": chunks,
        "citations": citations,
    }


def _offline_extractive_fallback(chunks: list[dict[str, Any]]) -> str:
    """Provides a grounded excerpt when GEMINI_API_KEY is not configured locally."""
    if not chunks:
        return ABSTENTION_MESSAGE
    top = chunks[0]
    body = top["text"]
    if body.startswith("[") and "]\n" in body:
        body = body.split("]\n", 1)[1]
    return (
        "Gemini API key is not configured yet, so here is the most relevant retrieved "
        "policy excerpt:\n\n"
        f"{body.strip()[:700]}"
    )


def _sse_event(event_type: str, payload: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    started = time.perf_counter()
    prep = _prepare_rag(req, request, settings)
    app_state = request.app.state

    if prep["cached"] is not None:
        cached = prep["cached"]
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        app_state.memory.add_turn(prep["conv_id"], prep["question"], cached["answer"])
        logger.info(
            "chat | cached=true | conv=%s | mode=%s | latency_ms=%.1f",
            prep["conv_id"],
            cached["retrieval_mode"],
            latency_ms,
        )
        return ChatResponse(
            answer=cached["answer"],
            sources=[SourceCitation(**s) for s in cached["sources"]],
            grounded=cached["grounded"],
            abstained=cached["abstained"],
            conversation_id=prep["conv_id"],
            rewritten_query=prep["rewritten_query"],
            retrieval_mode=cached["retrieval_mode"],
            confidence=cached["confidence"],
            cache_hit=True,
            latency_ms=latency_ms,
        )

    retrieval = prep["retrieval"]
    chunks = prep["chunks"]
    citations = prep["citations"]
    abstained = bool(retrieval["insufficient_context"])
    llm = app_state.llm

    try:
        if abstained:
            answer = ABSTENTION_MESSAGE
        elif not llm.is_configured:
            answer = _offline_extractive_fallback(chunks)
        else:
            answer = llm.generate_answer(prep["question"], chunks)
            if "couldn't find" in answer.lower() or "unavailable in the provided" in answer.lower():
                abstained = True
    except Exception as exc:
        logger.exception("LLM generation failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Failed to generate a response from the LLM provider. Please try again.",
        ) from exc

    latency_ms = round((time.perf_counter() - started) * 1000, 1)
    grounded = not abstained and len(citations) > 0

    payload_to_cache = {
        "answer": answer,
        "sources": [c.model_dump() for c in citations],
        "grounded": grounded,
        "abstained": abstained,
        "retrieval_mode": retrieval["mode"],
        "confidence": retrieval["confidence"],
    }
    if llm.is_configured:
        app_state.cache.set(prep["cache_key"], payload_to_cache)

    app_state.memory.add_turn(prep["conv_id"], prep["question"], answer)
    logger.info(
        "chat | cached=false | conv=%s | mode=%s | conf=%.3f | abstained=%s | latency_ms=%.1f",
        prep["conv_id"],
        retrieval["mode"],
        retrieval["confidence"],
        abstained,
        latency_ms,
    )

    return ChatResponse(
        answer=answer,
        sources=citations,
        grounded=grounded,
        abstained=abstained,
        conversation_id=prep["conv_id"],
        rewritten_query=prep["rewritten_query"],
        retrieval_mode=retrieval["mode"],
        confidence=retrieval["confidence"],
        cache_hit=False,
        latency_ms=latency_ms,
    )


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    started = time.perf_counter()
    prep = _prepare_rag(req, request, settings)
    app_state = request.app.state
    llm = app_state.llm

    def event_gen():
        if prep["cached"] is not None:
            cached = prep["cached"]
            yield _sse_event(
                "meta",
                {
                    "sources": cached["sources"],
                    "abstained": cached["abstained"],
                    "rewritten_query": prep["rewritten_query"],
                    "retrieval_mode": cached["retrieval_mode"],
                    "confidence": cached["confidence"],
                    "cache_hit": True,
                },
            )
            yield _sse_event("delta", {"text": cached["answer"]})
            app_state.memory.add_turn(prep["conv_id"], prep["question"], cached["answer"])
            latency_ms = round((time.perf_counter() - started) * 1000, 1)
            yield _sse_event("done", {"latency_ms": latency_ms})
            return

        retrieval = prep["retrieval"]
        chunks = prep["chunks"]
        citations = prep["citations"]
        abstained = bool(retrieval["insufficient_context"])
        source_dicts = [c.model_dump() for c in citations]

        yield _sse_event(
            "meta",
            {
                "sources": [] if abstained else source_dicts,
                "abstained": abstained,
                "rewritten_query": prep["rewritten_query"],
                "retrieval_mode": retrieval["mode"],
                "confidence": retrieval["confidence"],
                "cache_hit": False,
            },
        )

        collected: list[str] = []
        try:
            if abstained:
                collected.append(ABSTENTION_MESSAGE)
                yield _sse_event("delta", {"text": ABSTENTION_MESSAGE})
            elif not llm.is_configured:
                fallback = _offline_extractive_fallback(chunks)
                collected.append(fallback)
                yield _sse_event("delta", {"text": fallback})
            else:
                for token in llm.stream_answer(prep["question"], chunks):
                    collected.append(token)
                    yield _sse_event("delta", {"text": token})
        except Exception as exc:
            logger.exception("Streaming error: %s", exc)
            yield _sse_event(
                "error",
                {"detail": "LLM streaming failed. Please verify your GEMINI_API_KEY and try again."},
            )
            return

        full_answer = "".join(collected).strip()
        if llm.is_configured and full_answer:
            app_state.cache.set(
                prep["cache_key"],
                {
                    "answer": full_answer,
                    "sources": [] if abstained else source_dicts,
                    "grounded": not abstained and len(citations) > 0,
                    "abstained": abstained,
                    "retrieval_mode": retrieval["mode"],
                    "confidence": retrieval["confidence"],
                },
            )
        app_state.memory.add_turn(prep["conv_id"], prep["question"], full_answer)
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        logger.info(
            "chat_stream | conv=%s | mode=%s | conf=%.3f | abstained=%s | latency_ms=%.1f",
            prep["conv_id"],
            retrieval["mode"],
            retrieval["confidence"],
            abstained,
            latency_ms,
        )
        yield _sse_event("done", {"latency_ms": latency_ms})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/chat/reset")
def reset_chat(req: ResetSessionRequest, request: Request) -> dict[str, str]:
    request.app.state.memory.clear(req.conversation_id)
    return {"status": "cleared", "conversation_id": req.conversation_id}
