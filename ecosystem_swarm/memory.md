# AI Eco Swarm: Living Memory Stream

*Last Consolidated: 2026-12-31 | Protocol: MCP 2025-11-25 | Swarm Size: 10 Agents*

---

## 🏛️ Core Portfolio Architecture
- **Host Application**: `kprsnt.in` (Flask/Python runtime on Google Cloud Run, Jinja2/Bootstrap frontend).
- **Autonomous Swarm Pipeline**: `scripts/ecosystem_agents.py` executed daily via GitHub Actions (`.github/workflows/ecosystem_agents.yml`).
- **Protocol Interface**: FastMCP JSON-RPC 2.0 (`api/ai_eco_mcp.py`) supporting Stdio, HTTP (`/api/mcp`), and SSE transports.
- **Data Layers**:
  - Telemetry: `job_data/ecosystem_telemetry.json` (commit timelines, repository counts, language distributions).
  - Dev Logs: `AI_Eco_Blogs/` (structured project-by-project engineering summaries, served at `/aie/blogs`).
  - Knowledge Base: `api/data/projects.py` and `api/resume_data.py`.
  - Swarm Memory & Evolution: `ecosystem_swarm/` (`memory.md`, `memory_archive/`, `skills/`, `state/feedback.md`, `state/team-status.md`, `outbox/`, `daily_views/`, `weekly_meetings/`).

---

## 💡 Learned Engineering Patterns
- **2026-12-31**: Active engineering sprint touched 2 repos: kprsnt2/lean-mcp-proxy, kprsnt2/kprsnt.in.
- **2026-12-30**: Active engineering sprint touched 1 repos: kprsnt2/lean-mcp-proxy.
- **2026-12-22**: Swarm steady-state maintenance: verified telemetry parity and protocol readiness.
- **2026-12-20**: Active engineering sprint touched 1 repos: kprsnt2/kprsnt.in.
- **2026-12-17**: Active engineering sprint touched 1 repos: kprsnt2/MyAgents.
- **2026-12-09**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/dsh_deep_app.
- **2026-12-01**: Active engineering sprint touched 3 repos: kprsnt2/bday-bash, kprsnt2/bdaynanu, kprsnt2/kprsnt.in.
- **2026-11-30**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/bdaynanu.
- **2026-11-15**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/road-watch.
- **2026-11-10**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/local-coding-agents-lora.
- **2026-11-09**: Active engineering sprint touched 28 repos: kprsnt2/Geetha, kprsnt2/aibv2, kprsnt2/oc_bp_app.
- **2026-10-30**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/kprsnt-fredrin.
1. **GitHub API Rate-Limit Protection**: Sequential commit SHA lookups must remain capped (max 8 per run) with automatic unauthenticated public fallback when `GITHUB_TOKEN` is unavailable or rate-limited.
2. **Monotonic Telemetry Retention**: Never reset historical commit totals (baseline 987); append verified new commits without synthetic multiplication.
3. **Rolling 7-Day Timeline Preservation**: Maintain `commit_timeline_7d` structures to prevent visual dashboard charts from collapsing to zero during quiet cycles.
4. **Stdio MCP Cleanliness**: Standard input/output in MCP stdio mode must NEVER leak logging or debug print statements; stdout is strictly reserved for valid JSON-RPC 2.0 frames.
5. **Deterministic Fallback Generation**: LLM synthesis calls must have robust rule-based templates so CI pipelines never break if external API keys expire or rate limit.
---

## ⚠️ Active Constraints & Boundaries
- **Context Ceiling**: Keep `memory.md` under 4,000 words via deterministic compaction (triggers at `> 4,000` words, `> 12` dated bullets under `Learned Engineering Patterns`, or auto-evolve consolidation): keep all numbered permanent rules and non-dated sections, deduplicate exact dated bullets, keep the 10 newest dated bullets, evict oldest dated bullets first if still over 4,000 words, and archive evicted bullets to `ecosystem_swarm/memory_archive/YYYY-MM.md`.
- **Serverless Timeouts**: API routes in `api/index.py` must load swarm memory with zero blocking network overhead (direct local filesystem reads with fallback).
- **Public Portfolio Privacy**: Exclude sensitive environment variables, internal tokens, or personal identifiers outside established public profile constants.

---

## 🔄 Recurring Bottlenecks & Mitigations
- **Commit SHA Resolution**: Commits fetched without full git clone can lack parent SHAs; mitigation uses GitHub Commit Details API with caching.
- **Multi-Role Parity Drift**: Changes to project tags in `api/data/projects.py` can drift from resume skill mappings; guarded by Portfolio Sync Agent validations.
- **CI Git Concurrency**: Simultaneous commits to `main` during scheduled workflow runs; mitigation uses `git pull --rebase` and atomic `git diff --quiet` guards.

---

## 🎯 Active Weekly Focus & Strategic Roadmap
*(Updated via Weekly Swarm Alignment Council on 2026-12-28)*

1. **Goal 1: Refresh Deprecated Model Configurations**: Audit `api/ai_config.py` and replace any stale NVIDIA model references with currently supported equivalents. This should be treated as a preventive maintenance task to eliminate known configuration debt before it reappears in validation.
2. **Goal 2: Reintroduce Active Validation Signal**: Prioritize a small, low-risk engineering change to restore a fresh commit trail and re-exercise the ingestion, diff parsing, and daily reporting pipeline. The goal is to create a new empirical checkpoint for the swarm to assess.
3. **Goal 3: Strengthen Protocol Confidence**: Run a focused verification pass on MCP transport readiness, telemetry consistency, and fallback behavior under idle and active conditions. Confirm that the system continues to distinguish “no change” from “missing data” with high fidelity.
4. **Goal 4: Preserve Memory Discipline**: Continue enforcing compaction rules, keeping the living memory comfortably below the 4,000-word ceiling and archiving dated lessons deterministically. Maintain the current strong headroom so weekly synthesis remains lightweight and reliable.
