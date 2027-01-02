#!/usr/bin/env python3
"""
Score the site chat's retrieval against tests/evals/rag_golden.json.

    python scripts/eval_rag.py            # BM25 (what production runs)
    python scripts/eval_rag.py --verbose  # also list each miss

Prints hit@1, hit@3, hit@5 and MRR@5. Needs no API key. The same metrics
are asserted in tests/test_rag_eval.py, so CI fails if retrieval regresses.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.services.rag import get_lexical_index  # noqa: E402

GOLDEN_PATH = ROOT / "tests" / "evals" / "rag_golden.json"


def load_golden(path=GOLDEN_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))["questions"]


def evaluate(questions, search=None, k=5):
    """Return metrics plus per-question ranks (None when the answer is not in the top k)."""
    search = search or (lambda q, top_k: get_lexical_index().search(q, top_k=top_k))
    rows = []
    for item in questions:
        ids = [c.get("id") for _s, c in search(item["q"], k)]
        expected = set(item["expected"])
        rank = next((i + 1 for i, cid in enumerate(ids) if cid in expected), None)
        rows.append({"q": item["q"], "rank": rank, "retrieved": ids})
    n = max(len(rows), 1)

    def hit_at(cut):
        return sum(1 for r in rows if r["rank"] and r["rank"] <= cut) / n

    metrics = {
        "questions": len(rows),
        "hit@1": round(hit_at(1), 3),
        "hit@3": round(hit_at(3), 3),
        "hit@5": round(hit_at(5), 3),
        "mrr@5": round(sum(1.0 / r["rank"] for r in rows if r["rank"]) / n, 3),
    }
    return metrics, rows


def main(argv):
    metrics, rows = evaluate(load_golden())
    print(json.dumps(metrics, indent=2))
    if "--verbose" in argv:
        for r in rows:
            if not r["rank"] or r["rank"] > 1:
                print(f"- rank {r['rank']}: {r['q']} -> {r['retrieved'][:3]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
