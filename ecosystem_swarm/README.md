# AI Eco Swarm: Memory & Weekly Evolution Architecture

This directory houses the collective intelligence, persistent memory stream, daily agent debates, and weekly strategic council meeting minutes for the autonomous 10-agent AI swarm powering `kprsnt.in`.

---

## 🧠 Memory Hierarchy

The swarm operates with a three-tier memory model ensuring continuous self-evolution without unbound token growth:

```mermaid
graph TD
    A[Daily Trigger: GitHub Actions CRON] --> B[Tier 1: Daily Working Memory & Views]
    B -->|Daily Debate & Critique| C[ecosystem_swarm/daily_views/YYYY-MM-DD.md]
    C -->|Memory Ingestion & Compaction| D[Tier 2: Living Swarm Memory: memory.md]
    D -->|Persistent Grounding| E[10 Swarm Agents]
    B & C & D -->|Sunday Council Trigger| F[Tier 3: Weekly Alignment Council]
    F -->|Consensus & Roadmap| G[ecosystem_swarm/weekly_meetings/YYYY-Www.md]
    G -->|Updates Active Goals| D
    D & G --> H[FastMCP Server: eco://swarm/memory]
    D & G --> I[Dashboard: /ecosystem]
```

### 1. Tier 1: Daily Views (`ecosystem_swarm/daily_views/`)
- **Cadence**: Daily (Midnight UTC).
- **Format**: `YYYY-MM-DD.md`.
- **Purpose**: Captures inter-agent dialogue, project reviews, domain critiques, and contrarian perspectives on daily git commits and pipeline telemetry.
- **Participating Agents**:
  - **GitHub Scout**: Code commit analysis, git activity patterns, repository updates.
  - **Dashboard Agent**: Telemetry, velocity metrics, compensation benchmark shifts.
  - **MCP Engineer**: Tool invocation health, schema adherence, endpoint reliability.
  - **Docs & Knowledge Agent**: Skill contract compliance, knowledge drift detection.
  - **Ponytail Pruner**: Anti-bloat analysis, technical debt tracking, YAGNI enforcement.
  - **Adversarial Bar-Raiser**: Architecture stress-testing, failure mode detection.
  - **Cosmic Observer**: Cosmological computation, entropy analysis, universal inquiry.

### 2. Tier 2: Persistent Swarm Memory (`ecosystem_swarm/memory.md`)
- **Cadence**: Continuous living document.
- **Format**: Markdown with structured sections (Architecture, Learned Patterns, Active Constraints, Recurring Bottlenecks, Active Weekly Focus).
- **Compaction Rule (Deterministic, NOT LLM Summarization)**: Implemented in `scripts/swarm_evolution.py` and triggered when `memory.md` exceeds `4,000` words, dated bullets under `Learned Engineering Patterns` exceed `12`, or `consolidate=True` / auto-evolve runs:
  1. Keep all numbered permanent rules under `Learned Engineering Patterns` and all other sections (Architecture, Active Constraints, Recurring Bottlenecks, Weekly Focus) untouched.
  2. Collapse exact duplicate `- **YYYY-MM-DD**: ...` dated bullets to one copy.
  3. Sort unique dated bullets newest-first by ISO date and retain the **10 most recent**.
  4. If total words still exceed `4,000`, evict remaining dated bullets oldest-first (and flag `over_budget_permanent` in `state/feedback.md` if non-dated sections alone exceed `4,000` words).
  5. Archive evicted dated bullets (deduplicated) to `ecosystem_swarm/memory_archive/YYYY-MM.md`.
- **Self-Evolution Layer (adapted from pRAshAgents)**:
  - `ecosystem_swarm/skills/<slug>/SKILL.md` (+ `CHANGELOG.md`): compact (<150 lines) trigger-indexed skills with pre-commit validation and rollback on error.
  - `ecosystem_swarm/state/runs.jsonl`, `feedback.md`, `team-status.md`: 14-day telemetry (actual model/provider used, warnings, Scout blocks, outbox dedupe rejections, recurring lesson promotion candidates `>= 2x`).
  - `ecosystem_swarm/outbox/` (+ `processed/`): schema-validated file handoffs with double deduplication (explicit `dedupe_key`, normalized URL, or topic Jaccard `>= 0.75`).
  - Single-clock auto-evolve (`after_tasks=7`, `min_hours=24`, `max_days=7`, `only_if_changed`).
- **Availability**: Read directly during agent runs and exposed over MCP via `eco://swarm/memory`.

### 3. Tier 3: Weekly Strategic Council (`ecosystem_swarm/weekly_meetings/`)
- **Cadence**: Weekly (Every Sunday or >6 days elapsed).
- **Format**: `YYYY-Www.md` (ISO Year and Week number).
- **Purpose**:
  - Reviews 7-day velocity and commit distributions.
  - Evaluates architecture quality and identifies technical debt.
  - Reaches collective swarm consensus on the portfolio state.
  - Sets a prioritized 3–5 item roadmap for the upcoming week.
  - Automatically updates the "Active Weekly Focus" section in `memory.md`.

---

## 🤖 Swarm Personas & Responsibilities

| Agent | Domain | Swarm Dialogue Role | Key Focus |
|---|---|---|---|
| **GitHub Scout** | Source Control & Activity | Empirical Observer | Repo commits, code changes, SHA resolution, activity intensity |
| **Dashboard Agent** | Telemetry & Market | Velocity & Value Anchor | Velocity timelines, market compensation, analytics trends |
| **Portfolio Sync** | Asset Consistency | Parity Guardian | Multi-role resume consistency, project showcase parity |
| **MCP Engineer** | Protocol & Interface | Standards Enforcer | Model Context Protocol JSON-RPC compliance, tool schemas |
| **Docs Agent** | Knowledge Grounding | Architect & Memory Keeper | Skill prompt contracts, memory compaction, documentation |
| **Readme Agent** | Public Documentation | Visual Synthesizer | Architectural diagrams, external branding, badge integrity |
| **Ponytail Pruner** | Code Quality & Debt | Anti-Bloat Immune System | Dead code, YAGNI, `# ponytail:` debt tracking, prune candidates |
| **Adversarial Bar-Raiser** | Architecture Resilience | Staff+ Stress Tester | Rate limits, serverless ceilings, failure modes, gap analysis |
| **SOTA Trend Hunter** | Frontier Research | Horizon Scanner | Bleeding-edge AI, MCP specs, RFC upgrade proposals |
| **Cosmic Observer** | Universal Inquiry | Cosmological Lens | Entropy, thermodynamics, emergent complexity, daily chronicles |

---

## 🔌 Protocol Integration & Observability

1. **FastMCP Server (`api/ai_eco_mcp.py`)**:
   - `eco://swarm/memory`: Resource exposing `memory.md`.
   - `get_swarm_memory`: Tool returning living memory and active weekly goals.
   - `get_swarm_daily_views`: Tool returning recent daily agent perspective logs.
   - `get_swarm_weekly_meeting`: Tool returning latest weekly council minutes and roadmap.
2. **Ecosystem Dashboard (`/ecosystem`)**:
   - Displays current Swarm Collective Opinion, Active Weekly Goals, and links to daily/weekly records.
