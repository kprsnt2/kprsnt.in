"""
Retrieval evaluation for the site chat (api/services/rag.py).

Runs offline: BM25 needs no key. The thresholds sit a little below the
measured scores (25 questions, hit@5 1.00, hit@3 0.96, MRR@5 0.93 when this
was written), so a change that makes the chat worse at finding the right
facts fails CI. When you add a project or blog post, add a question to
tests/evals/rag_golden.json.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.services import rag  # noqa: E402
from scripts.eval_rag import evaluate, load_golden  # noqa: E402


def test_golden_ids_exist_in_corpus():
    """A renamed project silently breaks the eval; fail loudly instead."""
    corpus_ids = {c["id"] for c in rag.build_corpus()}
    missing = [(item["q"], e) for item in load_golden() for e in item["expected"] if e not in corpus_ids]
    assert not missing, f"Golden set references chunk ids that no longer exist: {missing}"


def test_corpus_ids_are_unique():
    ids = [c["id"] for c in rag.build_corpus()]
    assert len(ids) == len(set(ids))


def test_bm25_retrieval_quality():
    metrics, rows = evaluate(load_golden())
    misses = [r for r in rows if not r["rank"]]
    assert metrics["hit@5"] >= 0.92, (metrics, misses)
    assert metrics["hit@3"] >= 0.85, metrics
    assert metrics["mrr@5"] >= 0.80, metrics


def test_off_topic_question_retrieves_nothing_useful():
    results = rag.get_lexical_index().search("the and of to is", top_k=5)
    assert results == []


@pytest.fixture
def no_embeddings(monkeypatch):
    monkeypatch.setattr(rag, "_embeddings_cache", rag._EMBEDDINGS_MISSING)


def test_retrieve_uses_bm25_without_embeddings_or_key(no_embeddings):
    calls = []
    results, mode = rag.retrieve("What is mSeat?", top_k=3, embed_fn=lambda q: calls.append(q))
    assert mode == "bm25"
    assert results and "mseat" in results[0][1]["id"]
    assert calls == [], "No embedding request should be made when there is no embeddings file"


def test_retrieve_fuses_dense_and_bm25(monkeypatch):
    corpus = rag.build_corpus()
    target = next(c for c in corpus if c["id"] == "skills-languages")
    other = next(c for c in corpus if c["id"] == "about-prashanth")
    fake = {"chunks": [dict(target, embedding=[1.0, 0.0]), dict(other, embedding=[0.0, 1.0])]}
    monkeypatch.setattr(rag, "_embeddings_cache", fake)
    results, mode = rag.retrieve("What programming languages does he use?", top_k=3, embed_fn=lambda q: [1.0, 0.0])
    assert mode == "hybrid"
    assert results[0][1]["id"] == "skills-languages"
    assert all("embedding" not in c for _s, c in results)


def test_retrieve_survives_embedding_failure(monkeypatch):
    monkeypatch.setattr(rag, "_embeddings_cache", {"chunks": []})

    def boom(_q):
        raise RuntimeError("provider down")

    results, mode = rag.retrieve("What is AgentSwarm?", top_k=3, embed_fn=boom)
    assert mode == "bm25" and results


def test_reciprocal_rank_fusion_prefers_items_in_both_lists():
    a, b, c = {"id": "a"}, {"id": "b"}, {"id": "c"}
    fused = rag.reciprocal_rank_fusion([[(1, a), (1, b)], [(1, b), (1, c)]], top_k=3)
    assert [x[1]["id"] for x in fused][0] == "b"


def test_chat_endpoint_reports_retrieval(monkeypatch, no_embeddings):
    import api.index as index

    captured = {}

    def fake_llm(prompt, *a, **k):
        captured["prompt"] = prompt
        return "mSeat predicts MBBS seats."

    monkeypatch.setattr(index, "call_llm", fake_llm)
    monkeypatch.setattr(index, "_notify_owner", lambda *a, **k: None)
    client = index.app.test_client()
    res = client.post("/api/chat", json={"query": "What is mSeat?"}, headers={"Origin": "https://kprsnt.in"})
    assert res.status_code == 200, res.get_data(as_text=True)
    body = res.get_json()
    assert body["retrieval"] == "bm25"
    assert body["chunks_used"] > 0
    assert "mSeat" in captured["prompt"]


def test_chat_agent_gets_retrieved_facts(monkeypatch):
    import api.index as index

    seen = {}

    def fake_get_ai_response(message, agent_type="interview", history=None, relevant_context=""):
        seen["ctx"] = relevant_context
        return "ok"

    monkeypatch.setattr(index, "get_ai_response", fake_get_ai_response)
    monkeypatch.setattr(index, "_notify_owner", lambda *a, **k: None)
    client = index.app.test_client()
    res = client.post("/api/chat_agent", json={"message": "Does he have a Bhagavad Gita app?"},
                      headers={"Origin": "https://kprsnt.in"})
    assert res.status_code == 200, res.get_data(as_text=True)
    assert "Geetha" in seen["ctx"]
