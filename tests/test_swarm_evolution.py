"""
Tests for AI Eco self-evolution primitives (scripts/swarm_evolution.py)
and exact memory-compaction grounding across chat endpoints.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import swarm_evolution as evo  # noqa: E402


def _make_memory(dated_count: int = 15, extra_prose: str = "") -> str:
    bullets = "\n".join(
        f"- **2026-10-{i:02d}**: Sprint touched repo-{i:02d}."
        for i in range(1, dated_count + 1)
    )
    return f"""# AI Eco Swarm: Living Memory Stream

## 🏛️ Core Portfolio Architecture
- Flask/Python runtime on Google Cloud Run.
{extra_prose}

## 💡 Learned Engineering Patterns
{bullets}
- **2026-10-{dated_count:02d}**: Sprint touched repo-{dated_count:02d}.
1. **Permanent Rule One**: Keep rate-limit caps enforced.
2. **Permanent Rule Two**: Preserve monotonic telemetry.

## ⚠️ Active Constraints & Boundaries
- Keep memory.md under 4,000 words.
"""


def test_compact_memory_keeps_permanent_rules_and_newest_10():
    raw = _make_memory(dated_count=15)
    assert evo.should_compact_memory(raw) is True
    compacted, archived, over_budget = evo.compact_memory_text(raw)
    assert over_budget is False
    # Exact duplicate collapsed, newest 10 kept (15 down to 6), oldest 5 evicted.
    assert "Permanent Rule One" in compacted
    assert "Permanent Rule Two" in compacted
    assert "Active Constraints & Boundaries" in compacted
    assert compacted.count("Sprint touched repo-15.") == 1
    assert "Sprint touched repo-06." in compacted
    assert "Sprint touched repo-05." not in compacted
    assert len(archived) == 5
    assert any("repo-01" in b for b in archived)


def test_compact_memory_handles_patterns_as_last_section():
    raw = (
        "# Memory\n\n## 💡 Learned Engineering Patterns\n"
        + "\n".join(f"- **2026-11-{i:02d}**: Item {i}." for i in range(1, 14))
        + "\n1. **Rule A**: Keep me.\n"
    )
    compacted, archived, _ = evo.compact_memory_text(raw)
    assert "Rule A" in compacted
    assert "2026-11-13" in compacted
    assert "2026-11-03" not in compacted
    assert len(archived) == 3


def test_compact_memory_hard_ceiling_evicts_oldest_and_flags_permanent_overflow():
    big_prose = " ".join(["architecture"] * 4050)
    raw = _make_memory(dated_count=12, extra_prose=big_prose)
    compacted, archived, over_budget = evo.compact_memory_text(raw, max_words=4000)
    assert over_budget is True
    assert "Sprint touched repo-12." not in compacted
    assert "Permanent Rule One" in compacted
    assert len(archived) == 12


def test_archive_memory_bullets_is_monthly_and_idempotent(tmp_path):
    bullets = [
        "- **2026-09-05**: Alpha event.",
        "- **2026-10-02**: Beta event.",
    ]
    assert evo.archive_memory_bullets(tmp_path, bullets) == 2
    assert evo.archive_memory_bullets(tmp_path, bullets) == 0
    assert (tmp_path / "memory_archive" / "2026-09.md").exists()
    assert (tmp_path / "memory_archive" / "2026-10.md").exists()


def test_archive_search_finds_old_exception_without_recency_bias(tmp_path):
    evo.archive_memory_bullets(tmp_path, [
        "- **2025-01-03**: Rare exception: token=abc123 quorum mismatch on cosmos relay.",
        "- **2026-12-19**: Routine maintenance update.",
    ])
    hits = evo.search_memory_archive(tmp_path, "token=zzz999 quorum mismatch cosmos")
    assert hits and "quorum mismatch" in hits[0]["text"]
    assert hits[0]["source"] == "memory_archive/2025-01.md"


def test_skills_library_validation_and_progressive_disclosure(tmp_path):
    skill_dir = tmp_path / "skills" / "demo-skill"
    skill_dir.mkdir(parents=True)
    skill_md = skill_dir / "SKILL.md"
    skill_md.write_text(
        "---\nname: demo-skill\ndescription: Verify commit SHA grounding during Scout runs.\n---\n"
        "## Procedure\n1. Check every SHA.\n\nLast updated: 2026-12-20: init.\n",
        encoding="utf-8",
    )
    assert evo.validate_skills(tmp_path) == []
    block = evo.skills_prompt_block(tmp_path, "Scout commit SHA", max_skills=1)
    assert "ACTIVE SKILL `demo-skill`" in block
    assert "Check every SHA." in block

    # Live repo skills must pass validation too.
    assert evo.validate_skills(ROOT / "ecosystem_swarm") == []

    # Absolute path and missing footer fail validation.
    skill_md.write_text(
        "---\nname: wrong-name\ndescription: bad\n---\nC:\\Users\\alice\\secret.txt\n",
        encoding="utf-8",
    )
    errs = evo.validate_skills(tmp_path)
    assert any("name" in e for e in errs)
    assert any("Last updated:" in e for e in errs)
    assert any("absolute path" in e for e in errs)


def test_outbox_double_dedupe_and_explicit_key(tmp_path):
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    # arXiv abs vs pdf normalize to same key.
    assert evo.normalize_url("https://arxiv.org/abs/2501.12345v2?utm_source=x") == "arxiv:2501.12345"
    assert evo.normalize_url("https://arxiv.org/pdf/2501.12345.pdf") == "arxiv:2501.12345"

    item1 = {
        "from_agent": "council",
        "to_agent": "scout",
        "type": "proposal",
        "title": "Audit MCP schema drift",
        "input": "Check https://arxiv.org/abs/2501.12345?utm_source=test",
        "why": "Keep MCP specs synced.",
    }
    ok, _ = evo.enqueue_outbox_item(tmp_path, item1, now=now)
    assert ok
    # Second identical file dropped into outbox manually tests run-time dedupe.
    ok2, _ = evo.enqueue_outbox_item(tmp_path, {
        **item1,
        "input": "Check https://arxiv.org/pdf/2501.12345.pdf",
    }, now=now)
    assert ok2  # seen ledger only populates on process_outbox()

    res = evo.process_outbox(tmp_path, now=now)
    assert res["processed"] == 1
    assert res["rejected"] == 1
    assert len(res["duplicates"]) == 1

    # Enqueue now sees ledger and rejects immediately.
    ok3, reason3 = evo.enqueue_outbox_item(tmp_path, item1, now=now)
    assert not ok3 and reason3.startswith("duplicate:")

    # Explicit dedupe_key allows multi-phase follow-up sharing the same URL.
    ok4, _ = evo.enqueue_outbox_item(tmp_path, {
        **item1,
        "title": "Audit MCP schema drift phase 2",
        "dedupe_key": "mcp-audit-phase-2",
    }, now=now)
    assert ok4


def test_evolve_clock_and_promotion_with_rollback(tmp_path):
    base = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    # Seed valid target skill.
    sk_dir = tmp_path / "skills" / "ground-truth-audit"
    sk_dir.mkdir(parents=True)
    sk_path = sk_dir / "SKILL.md"
    sk_path.write_text(
        "---\nname: ground-truth-audit\ndescription: Scout verification rules.\n---\n"
        "## Pitfalls\n- Keep verified SHAs.\n\nLast updated: 2026-12-01: seed.\n",
        encoding="utf-8",
    )

    # Record 7 runs with a recurring lesson key.
    for i in range(7):
        evo.append_run_record(tmp_path, {
            "ts": (base + timedelta(days=i)).isoformat(),
            "date": (base + timedelta(days=i)).strftime("%Y-%m-%d"),
            "actual_models": ["gemini:gemini-flash-latest"],
            "lesson_keys": ["scout-unverified-sha"] if i in (2, 5) else [],
            "warnings": [],
        })
    state = evo.evolve_state(tmp_path, now=base + timedelta(days=7))
    assert state["due"] is True

    ev = evo.run_auto_evolve(
        tmp_path,
        compact_fn=lambda: {"compacted": True, "archived_count": 2},
        lesson_rows=[{"key": "scout-unverified-sha", "text": "Only cite SHAs in recent_commits."}],
        now=base + timedelta(days=7),
    )
    assert ev["ran"] is True
    assert "ground-truth-audit" in ev["skills_changed"]
    assert "[scout-unverified-sha]" in sk_path.read_text(encoding="utf-8")
    assert "ground-truth-audit" in (tmp_path / "skills" / "CHANGELOG.md").read_text(encoding="utf-8")

    # Snapshots reflect actual model and feedback.
    snap = evo.build_snapshots(
        tmp_path,
        memory_stats={"word_count": 690, "compacted": True, "archived_count": 2},
        evolve_info=ev,
        overall_fitness=94.8,
        now=base + timedelta(days=7),
    )
    assert snap["skill_errors"] == []
    fb = Path(snap["feedback_path"]).read_text(encoding="utf-8")
    ts = Path(snap["team_status_path"]).read_text(encoding="utf-8")
    assert "scout-unverified-sha" in fb
    assert "gemini:gemini-flash-latest" in ts

    # Rollback test: if a skill exceeds 150 lines during promotion, edit is reverted.
    bloated = sk_path.read_text(encoding="utf-8") + ("\n- filler line" * 150)
    sk_path.write_text(bloated, encoding="utf-8")
    evo.append_run_record(tmp_path, {
        "ts": (base + timedelta(days=8)).isoformat(),
        "date": "2026-12-09",
        "lesson_keys": ["second-repeat", "second-repeat"],
        "warnings": [],
    })
    ev2 = evo.run_auto_evolve(
        tmp_path,
        compact_fn=lambda: {"compacted": False, "archived_count": 0},
        lesson_rows=[{"key": "second-repeat", "text": "Should roll back."}],
        now=base + timedelta(days=8),
        force=True,
    )
    assert ev2["validation_errors"]
    assert "[second-repeat]" not in sk_path.read_text(encoding="utf-8")


def test_update_swarm_memory_compacts_and_archives(tmp_path, monkeypatch):
    import scripts.ecosystem_agents as orch

    monkeypatch.setattr(orch, "SWARM_DIR", tmp_path)
    monkeypatch.setattr(orch, "SWARM_MEMORY_PATH", tmp_path / "memory.md")
    (tmp_path / "memory.md").write_text(_make_memory(dated_count=14), encoding="utf-8")
    assert orch.update_swarm_memory(new_insights=["Sprint touched repo-15."]) is True
    updated = (tmp_path / "memory.md").read_text(encoding="utf-8")
    assert "Permanent Rule One" in updated
    assert (tmp_path / "memory_archive").exists()


def test_chat_and_interview_expose_compaction_retention_rules():
    from api.services import rag
    from api.services.live_data import get_live_ecosystem_summary
    from api.data.portfolio_kb import get_interview_context

    # Force fresh lexical index for this test process.
    rag._lexical_index = None
    question = (
        "You said AI Eco capped its persistent memory at 4,000 words. "
        "What is one specific rule the published project uses to decide which "
        "information to keep during compaction?"
    )
    hits, mode = rag.retrieve(question, top_k=3)
    assert mode == "bm25"
    assert hits and hits[0][1]["id"] == "aieco-memory-compaction"
    chunk_text = hits[0][1]["text"]
    assert "10 most recent" in chunk_text
    assert "memory_archive/YYYY-MM.md" in chunk_text
    assert "NOT LLM summarization" in chunk_text

    # Also present in live ecosystem summary and interview context (no RAG step on /api/interview).
    assert "10 newest dated bullets" in get_live_ecosystem_summary()
    assert "10 newest dated bullets" in get_interview_context()
