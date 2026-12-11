"""
Tests for the swarm upgrades: honest Scout input, the verification gate,
the lessons feedback loop, model health checks, measured fitness scores
and the critic's Cloud Run latency budget.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.ecosystem_agents as orch  # noqa: E402


@pytest.fixture
def swarm_tmp(tmp_path, monkeypatch):
    """Point every swarm write at a temp dir, seeded with the live targets."""
    (tmp_path / "targets.json").write_text(
        (ROOT / "ecosystem_swarm" / "targets.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(orch, "SWARM_DIR", tmp_path)
    monkeypatch.setattr(orch, "INPUTS_DIR", tmp_path / "blogs")
    monkeypatch.setattr(orch, "record_state_block", lambda *a, **k: {})
    return tmp_path


STATS = {
    "recent_activity": ["[kprsnt2/kprsnt.in] commit 1a2b3c4: add retrieval evals"],
    "recent_commits": [{"sha": "1a2b3c4", "repo": "kprsnt2/kprsnt.in", "message": "add retrieval evals"}],
    "active_repos_touched": ["kprsnt2/kprsnt.in"],
}


# ── Scout input: bot and shallow-boundary commits ──────────────────────

def test_is_bot_commit():
    assert orch.is_bot_commit("🤖 Auto-update: Swarm Memory, Daily Views & Telemetry", "someone")
    assert orch.is_bot_commit("anything", "github-actions[bot]")
    assert not orch.is_bot_commit("feat: hybrid retrieval", "Prashanth")


def _git(cwd, *args, author="Dev"):
    env = {"GIT_AUTHOR_NAME": author, "GIT_AUTHOR_EMAIL": "d@example.com",
           "GIT_COMMITTER_NAME": author, "GIT_COMMITTER_EMAIL": "d@example.com",
           "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(cwd)}
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=env)


def test_local_git_activity_skips_bot_commits_and_reads_bodies(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "a.py").write_text("x = 1\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: real work", "-m", "line one\nline two")
    (repo / "b.json").write_text("{}\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "🤖 Auto-update: Swarm Memory", author="github-actions[bot]")
    monkeypatch.setattr(orch, "BASE_DIR", repo)

    commits = orch.fetch_local_git_activity(hours=24)
    assert [c["subject"] for c in commits] == ["feat: real work"]
    assert "line two" in commits[0]["body"]
    assert any("a.py" in f for f in commits[0]["files"])


def test_local_git_activity_skips_shallow_boundary(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _git(src, "init", "-q")
    for i in range(2):
        (src / f"f{i}.py").write_text(f"v = {i}\n")
        _git(src, "add", ".")
        _git(src, "commit", "-q", "-m", f"commit {i}")
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{src}", str(clone))
    monkeypatch.setattr(orch, "BASE_DIR", clone)
    # The only commit in a depth-1 clone is the boundary; git would list the
    # whole tree as added, so it must not count as activity.
    assert orch.fetch_local_git_activity(hours=24) == []


# ── Verification gate ──────────────────────────────────────────────────

def test_gate_flags_unknown_sha_and_inactive_repo():
    draft = ("Today commit 1a2b3c4 added evals and commit deadbeef9 rewrote auth.\n"
             "### Project: `kprsnt.in`\nstuff\n### Project: `ghost-repo`\nmore")
    _, report = orch.audit_scout_draft(draft, STATS)
    assert "Unverified commit SHA: deadbeef9" in report["unverified"]
    assert "Unverified repository section: ghost-repo" in report["unverified"]
    assert report["refs_total"] == 4 and report["refs_verified"] == 2
    assert report["fidelity_pct"] == 50.0


def test_gate_passes_grounded_draft_and_sanitizes_cliches():
    draft = "Commit 1a2b3c4 is like a spellchecker.\n### Project: `kprsnt.in`\nok"
    _, report = orch.audit_scout_draft(draft, STATS)
    assert report["unverified"] == []
    assert report["fidelity_pct"] == 100.0
    assert report["sanitized"]


# ── Lessons ────────────────────────────────────────────────────────────

def test_lessons_dedupe_by_key_and_stay_bounded(swarm_tmp):
    orch.record_lesson("same", "first wording")
    orch.record_lesson("same", "second wording")
    lessons = orch.load_lessons()
    assert len(lessons) == 1 and lessons[0]["text"] == "second wording"

    for i in range(orch.MAX_LESSONS + 5):
        orch.record_lesson(f"k{i}", f"lesson {i}")
    lessons = orch.load_lessons()
    assert len(lessons) == orch.MAX_LESSONS
    assert lessons[0]["key"] == f"k{orch.MAX_LESSONS + 4}"  # newest first
    assert "lesson" in orch.lessons_prompt_block()


# ── Scout blog: retry, block, publish ──────────────────────────────────

GOOD = "---\ntitle: x\n---\nCommit 1a2b3c4 added evals.\n### Project: `kprsnt.in`\nok"
BAD = "---\ntitle: x\n---\nCommit 9f9f9f9 changed 447 files.\n### Project: `kprsnt.in`\nok"


def test_blog_retries_once_then_publishes_and_records_lesson(swarm_tmp, monkeypatch):
    replies = iter([BAD, GOOD])
    prompts = []

    def fake_llm(prompt, **kw):
        prompts.append(prompt)
        return next(replies)

    monkeypatch.setattr(orch, "call_llm", fake_llm)
    report = orch.generate_blog_draft(dict(STATS))
    assert report["published"] is True and report["retried"] is True
    assert report["first_draft_fidelity_pct"] == 50.0
    assert "FAILED VERIFICATION" in prompts[1] and "9f9f9f9" in prompts[1]
    assert list((swarm_tmp / "blogs").glob("github-activity-*.md"))
    assert any(lsn["key"] == "scout-unverified-sha" for lsn in orch.load_lessons())


def test_blog_not_published_when_retry_still_fails(swarm_tmp, monkeypatch):
    monkeypatch.setattr(orch, "call_llm", lambda prompt, **kw: BAD)
    report = orch.generate_blog_draft(dict(STATS))
    assert report["published"] is False
    assert not (swarm_tmp / "blogs").exists() or not list((swarm_tmp / "blogs").glob("*.md"))


def test_blog_prompt_includes_lessons(swarm_tmp, monkeypatch):
    orch.record_lesson("scout-unverified-sha", "Cite only SHAs listed in the activity.")
    seen = []
    monkeypatch.setattr(orch, "call_llm", lambda prompt, **kw: seen.append(prompt) or GOOD)
    orch.generate_blog_draft(dict(STATS))
    assert "Cite only SHAs listed in the activity." in seen[0]


# ── Model health ───────────────────────────────────────────────────────

class _Resp:
    def __init__(self, status, ids):
        self.status_code = status
        self._ids = ids

    def json(self):
        return {"data": [{"id": i} for i in self._ids]}


def test_model_health_lists_missing_models_and_skips_providers_without_keys(swarm_tmp, monkeypatch):
    for env in ("OPENAI_API_KEY", "NVIDIA_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(env, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    from api.ai_config import GEMINI_MODEL
    calls = []

    def fake_get(url, headers=None, timeout=None):
        calls.append(url)
        return _Resp(200, ["models/some-other-model"])

    report = orch.check_model_health(http_get=fake_get)
    assert len(calls) == 1 and calls[0].endswith("/models")
    assert report["providers"]["openai"]["status"].startswith("skipped")
    assert report["missing"] == [f"gemini:{GEMINI_MODEL}"]
    assert report["served_pct"] == 0.0
    saved = json.loads((swarm_tmp / "model_health.json").read_text())
    assert "test-key" not in json.dumps(saved)


def test_model_health_strips_models_prefix(swarm_tmp, monkeypatch):
    for env in ("OPENAI_API_KEY", "NVIDIA_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(env, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    from api.ai_config import GEMINI_MODEL
    report = orch.check_model_health(http_get=lambda *a, **k: _Resp(200, [f"models/{GEMINI_MODEL}"]), save=False)
    assert report["missing"] == [] and report["served_pct"] == 100.0


def test_model_health_survives_http_errors(swarm_tmp, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    for env in ("OPENAI_API_KEY", "NVIDIA_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(env, raising=False)

    def boom(*a, **k):
        raise TimeoutError()

    report = orch.check_model_health(http_get=boom, save=False)
    assert report["providers"]["gemini"]["status"].startswith("unreachable")
    assert report["served_pct"] is None


# ── Measured fitness ───────────────────────────────────────────────────

def test_fitness_uses_measured_results_and_keeps_old_values_otherwise(swarm_tmp):
    before = json.loads((swarm_tmp / "targets.json").read_text())["targets"]
    results = {
        "scout": {"first_draft_fidelity_pct": 50.0, "fidelity_pct": 100.0},
        "portfolio": {"pct": 66.7},
        "mcp": {"pct": 90.0},
        "readme": {"pct": 80.0},
        "trend": {"model_health": {"served_pct": 87.5}},
    }
    data = orch.evaluate_swarm_targets(STATS, save=False, results=results)
    t = data["targets"]
    assert t["agent_1_github_scout"]["current_value"] == 50.0
    assert t["agent_3_portfolio_sync"]["current_value"] == 66.7
    assert t["agent_4_mcp_engineer"]["current_value"] == 90.0
    assert t["agent_6_readme_agent"]["current_value"] == 80.0
    assert t["agent_9_trend_hunter"]["current_value"] == 87.5

    data = orch.evaluate_swarm_targets(STATS, save=False, results={})
    assert data["targets"]["agent_9_trend_hunter"]["current_value"] == before["agent_9_trend_hunter"]["current_value"]


# ── Critic latency budget ──────────────────────────────────────────────

def test_cloud_run_timeouts_read_from_service_yaml():
    llm, req = orch._cloud_run_timeouts()
    assert llm > 0 and req >= 60
    assert orch._provider_chain_length() >= 4


def test_critic_gap01_follows_the_budget(swarm_tmp, monkeypatch):
    monkeypatch.setattr(orch, "_cloud_run_timeouts", lambda: (60.0, 300.0))
    monkeypatch.setattr(orch, "_provider_chain_length", lambda: 8)
    res = orch.run_critic_agent(STATS)
    assert res["gap01"] == "ACTIVE"

    monkeypatch.setattr(orch, "_cloud_run_timeouts", lambda: (20.0, 300.0))
    res = orch.run_critic_agent(STATS)
    assert res["gap01"] == "MITIGATED"
