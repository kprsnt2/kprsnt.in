# AI Eco Swarm: Living Memory Stream

*Last Consolidated: 2026-12-18 | Protocol: MCP 2025-11-25 | Swarm Size: 10 Agents*

---

## 🏛️ Core Portfolio Architecture
- **Host Application**: `kprsnt.in` (Flask/Python runtime on Vercel Serverless with Next.js/React frontend components).
- **Autonomous Swarm Pipeline**: `scripts/ecosystem_agents.py` executed daily via GitHub Actions (`.github/workflows/ecosystem_agents.yml`).
- **Protocol Interface**: FastMCP JSON-RPC 2.0 (`api/ai_eco_mcp.py`) supporting Stdio, HTTP (`/api/mcp`), and SSE transports.
- **Data Layers**:
  - Telemetry: `job_data/ecosystem_telemetry.json` (commit timelines, compensation benchmarks, language distributions).
  - Dev Logs: `AI_Eco_Blogs/` (structured project-by-project engineering summaries).
  - Knowledge Base: `api/data/projects.py` and `api/resume_data.py`.
  - Swarm Memory: `ecosystem_swarm/` (daily views, weekly meetings, living memory stream).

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
- **2026-10-22**: Active engineering sprint touched 2 repos: kprsnt2/AILearn, kprsnt2/kprsnt.in.
- **2026-10-18**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/medicare-enrollment-sim.
- **2026-10-11**: Active engineering sprint touched 2 repos: agentvivekkumar/dontbemichael, kprsnt2/kprsnt.in.
- **2026-10-08**: Active engineering sprint touched 3 repos: kprsnt2/solari-cookbook-ai-career, kprsnt2/kprsnt.in, kprsnt2/AgentSwarm.
- **2026-10-04**: Active engineering sprint touched 2 repos: kprsnt2/AgentSwarm, kprsnt2/kprsnt.in.
- **2026-10-03**: Active engineering sprint touched 6 repos: kprsnt2/dsh_deep_app, kprsnt2/AgentSwarm, kprsnt2/oc_bp_app.
- **2026-10-02**: Active engineering sprint touched 5 repos: kprsnt2/pRash, kprsnt2/oc_spacebunny_app, kprsnt2/oc_fredge_app.
- **2026-10-01**: Active engineering sprint touched 3 repos: kprsnt2/pRash_AGY, kprsnt2/pRash_STEP, kprsnt2/kprsnt.in.
- **2026-09-30**: Active engineering sprint touched 7 repos: kprsnt2/pRash_AGY_Opus, kprsnt2/pRash_OMP, kprsnt2/pRash_STEP.
- **2026-09-21**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/kbs-math.
- **2026-09-18**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/ac_awakening.
- **2026-09-17**: Active engineering sprint touched 4 repos: kprsnt2/mlc_website, kprsnt2/MyLocalCLI, kprsnt2/kprsnt.in.
- **2026-09-16**: Active engineering sprint touched 5 repos: kprsnt2/ac_zcode, kprsnt2/kprsnt-shuttle, kprsnt2/kprsnt.in.
- **2026-09-14**: Active engineering sprint touched 4 repos: kprsnt2/kprsnt.in, kprsnt2/ac_zcode, kprsnt2/ac-omp.
- **2026-09-13**: Active engineering sprint touched 2 repos: kprsnt2/kprsnt.in, kprsnt2/agentscosomos_OMP.
- **2026-09-12**: Active engineering sprint touched 3 repos: kprsnt2/mSeat, kprsnt2/kprsnt.in, kprsnt2/agentscosomos_OMP.
- **2026-09-11**: Active engineering sprint touched 3 repos: kprsnt2/agentscosomos_OMP, kprsnt2/kprsnt.in, kprsnt2/AgentCosmos.
- **2026-09-10**: Active engineering sprint touched 2 repos: kprsnt2/AgentCosmos, kprsnt2/kprsnt.in.
- **2026-09-07**: Active engineering sprint touched 1 repos: kprsnt2/kprsnt.in.
- **2026-09-06**: Active engineering sprint touched 3 repos: kprsnt2/kprsnt.in, kprsnt2/retail_shelf_intelligence, kprsnt2/kprsnt-vercel-rust.
- **2026-09-05**: Swarm steady-state maintenance: verified telemetry parity and protocol readiness.
- **2026-09-05**: Active engineering sprint touched 2 repos: kprsnt2/mSeat, kprsnt2/kprsnt.in.
1. **GitHub API Rate-Limit Protection**: Sequential commit SHA lookups must remain capped (max 8 per run) with automatic unauthenticated public fallback when `GITHUB_TOKEN` is unavailable or rate-limited.
2. **Monotonic Telemetry Retention**: Never reset historical commit totals (baseline 987); append verified new commits without synthetic multiplication.
3. **Rolling 7-Day Timeline Preservation**: Maintain `commit_timeline_7d` structures to prevent visual dashboard charts from collapsing to zero during quiet cycles.
4. **Stdio MCP Cleanliness**: Standard input/output in MCP stdio mode must NEVER leak logging or debug print statements; stdout is strictly reserved for valid JSON-RPC 2.0 frames.
5. **Deterministic Fallback Generation**: LLM synthesis calls must have robust rule-based templates so CI pipelines never break if external API keys expire or rate limit.

---

## ⚠️ Active Constraints & Boundaries
- **Context Ceiling**: Keep `memory.md` under 4,000 words. When approaching the threshold, consolidate daily insights into high-entropy engineering heuristics.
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
