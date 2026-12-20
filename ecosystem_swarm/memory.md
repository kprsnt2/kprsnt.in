# AI Eco Swarm: Living Memory Stream

*Last Consolidated: 2026-12-19 | Protocol: MCP 2025-11-25 | Swarm Size: 10 Agents*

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
- **2026-12-17**: Active engineering sprint touched 1 repos: kprsnt2/MyAgents.
- **2026-12-09**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/dsh_deep_app.
- **2026-12-01**: Active engineering sprint touched 3 repos: kprsnt2/bday-bash, kprsnt2/bdaynanu, kprsnt2/kprsnt.in.
- **2026-11-30**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/bdaynanu.
- **2026-11-15**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/road-watch.
- **2026-11-10**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/local-coding-agents-lora.
- **2026-11-09**: Active engineering sprint touched 28 repos: kprsnt2/Geetha, kprsnt2/aibv2, kprsnt2/oc_bp_app.
- **2026-10-30**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/kprsnt-fredrin.
- **2026-10-29**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt-fredrin, kprsnt2/kprsnt.in.
- **2026-10-25**: Active engineering sprint touched 3 repos: kprsnt2/VAERSight, kprsnt2/kprsnt.in, kprsnt2/medicare-enrollment-sim.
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
*(Updated via Weekly Swarm Alignment Council on 2026-12-14)*

1. **Goal 1: Fix the Model Configuration Drift**: Update `api/ai_config.py` to replace deprecated NVIDIA model references with currently supported alternatives. This should be treated as a priority hardening task because it directly affects runtime reliability and downstream agent execution.
2. **Goal 2: Validate MCP Surface Completeness**: Review the newly expanded MCP protocol tooling and confirm all exposed methods, transports, and schema expectations are documented and regression-tested. The goal is to ensure the protocol layer remains stable as the swarm’s interface footprint grows.
3. **Goal 3: Strengthen Telemetry Guardrails**: Add or refine checks that distinguish true inactivity from ingestion failures, and ensure weekly summaries can continue to trust the zero-commit signal. This will preserve confidence in the swarm’s empirical reporting during maintenance windows.
4. **Goal 4: Convert Maintenance Wins into Visible Delivery**: Identify one user-facing or workflow-visible improvement that can be shipped from the current stable base. The week’s maintenance posture is a good opportunity to turn operational stability into a measurable product increment.
