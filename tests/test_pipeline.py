from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services.cache import TTLCache
from app.services.chunking import chunk_document
from app.services.document_loader import load_all_pdfs
from app.services.memory import ConversationMemory
from app.services.preprocessing import clean_page_text, fix_currency_symbols


def test_rupee_symbol_fix_preserves_numbers():
    raw = "Minimum deposit is I1,000 up to I50,00,000 and income above I1.5L/mo."
    fixed, count = fix_currency_symbols(raw)
    assert fixed == "Minimum deposit is ₹1,000 up to ₹50,00,000 and income above ₹1.5L/mo."
    assert count == 3


def test_clean_page_text_strips_toc_and_markdown():
    raw = (
        "Table of Contents\n"
        "• [Section 1: Test](#section-1)\n"
        "Section 1: Rates\n"
        "Senior citizens get **0.50% p.a.** extra above I40,000.\n"
    )
    cleaned, stats = clean_page_text(raw)
    assert "Table of Contents" not in cleaned
    assert "(#section-1)" not in cleaned
    assert "**" not in cleaned
    assert "₹40,000" in cleaned
    assert stats["rupee_fixes"] == 1
    assert stats["toc_lines_removed"] == 1


def test_all_six_pdfs_load_and_deduplicate():
    settings = get_settings()
    docs = load_all_pdfs(settings.resolved_data_dir)
    assert len(docs) == 6

    total_chunks = 0
    total_deduped_faqs = 0
    for doc in docs:
        chunks, stats = chunk_document(doc)
        assert len(chunks) > 0
        total_chunks += len(chunks)
        total_deduped_faqs += stats["deduped_faqs"]
        for ch in chunks:
            assert ch["metadata"]["source"] == doc["source"]
            assert ch["metadata"]["page"] >= 1
            assert ch["metadata"]["section"]

    assert total_deduped_faqs == 540  # 90 duplicate FAQs removed per PDF
    assert 90 <= total_chunks <= 160


def test_cache_and_memory():
    cache = TTLCache(max_size=2, ttl_seconds=60)
    cache.set("k1", {"v": 1})
    cache.set("k2", {"v": 2})
    assert cache.get("k1") == {"v": 1}
    cache.set("k3", {"v": 3})  # Evicts k2 (LRU)
    assert cache.get("k2") is None
    assert cache.get("k3") == {"v": 3}

    mem = ConversationMemory(max_turns=2)
    mem.add_turn("s1", "q1", "a1")
    mem.add_turn("s1", "q2", "a2")
    mem.add_turn("s1", "q3", "a3")
    hist = mem.get_history("s1")
    assert len(hist) == 2
    assert hist[0]["question"] == "q2"
    mem.clear("s1")
    assert mem.get_history("s1") == []


def test_api_health_chat_and_validation():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["indexed_documents"] == 6
        assert data["indexed_chunks"] > 0

        # Empty question rejected cleanly
        bad = client.post("/api/chat", json={"question": "   "})
        assert bad.status_code == 400

        # Supported question returns grounded citations from sample_5.pdf
        ok = client.post(
            "/api/chat",
            json={
                "question": "What is the foreclosure charge if I close my personal loan within 18 months?",
                "conversation_id": "test_conv",
            },
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["abstained"] is False
        assert any(s["document"] == "sample_5.pdf" for s in body["sources"])
        assert all(0.0 <= s["relevance_score"] <= 1.0 for s in body["sources"])

        # Unsupported home loan question must abstain
        miss = client.post(
            "/api/chat",
            json={"question": "Does FinBase offer a home loan with a 30-year tenure?"},
        )
        assert miss.status_code == 200
        assert miss.json()["abstained"] is True

        # Reset session endpoint
        rst = client.post("/api/chat/reset", json={"conversation_id": "test_conv"})
        assert rst.status_code == 200
