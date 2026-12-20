# How My 12-Agent Local Team Self-Evolves in Production (and Where It Can't)

> Inside pRAsh Agents' file-backed skill loop: 32 skills across 11 open agent desks, real workflow rewrites driven by hub error counts, and the hard boundary where prompt self-improvement meets upstream API outages.

Most "self-improving AI agent" demos fail in one of two ways: either the agent rewrites its own instructions into vague mush, or "learning" just means stuffing another note into a hidden database nobody ever checks.

**In plain English:** Think of a kitchen crew sharing a recipe binder. When a cook burns a sauce or bugs the head chef needlessly, the manager puts a tally on the wall. Every few shifts, the cook updates the recipe card so the crew skips that mistake next time.

When I added self-evolution to **pRAsh Agents**—my **zero-dependency** (no third-party packages) Node.js hub running **headless** (background, screen-free) Claude Code (`claude`) and Antigravity (`agy`) **CLIs** (command-line tools) on a Windows laptop—every lesson had to land as plain **Markdown** (human-readable text files) tracked in **git** (a version-history tool), triggered by real hub numbers rather than guesswork.

As of Chief's December 17, 2026 live snapshot, the team's `11` open agent workspaces (excluding one isolated specialist desk in the `12`-agent setup) have written **32 reusable skills** (`33` including the shared `skill-craft` guide). Looking at what changed—and what still failed—shows both why file-backed self-evolution works and where it hits a wall.

## How the self-evolution loop actually works

Instead of letting agents rewrite their prompts mid-task with zero guardrails, the hub wires four small modules together (`hub/hub.mjs`, `hub/skills.mjs`, `hub/snapshot.mjs`, and `hub/scheduler.mjs`):

```text
  finished tasks / chats ──▶ maybeAutoEvolve() or weekly slot (only_if_changed)
                                   │
                                   ▼
  hub/snapshot.mjs writes state/feedback.md (14d questions, denials, repeats)
                                   │
                                   ▼
  syncSkillsIn() mirrors shared/skills + skills/ (SHA-1 baseline) ──▶ run
                                   │
                                   ▼
  agent updates skills/, lessons.md, AGENTS.md, modes.md
                                   │
                                   ▼
  syncSkillsOut() + gitlog.mjs local commit (never pushes)
```

In `hub/hub.mjs`, the default cadence sits in one constant:

```js
export const EVOLVE_DEFAULTS = {
  auto: true,
  after_tasks: 8,
  min_hours: 24,
  max_days: 7,
};
```

Four mechanics stop this loop from drifting or burning **quota** (daily/weekly usage allowance):

1. **Two triggers on one clock:** `maybeAutoEvolve()` queues a low-priority `evolve` pass once an agent reaches `after_tasks: 8` units (`tasksSince + Math.floor(chatsSince / 5)`) and `min_hours: 24`. Quieter agents use staggered weekly `evolve` slots in `config.json` with `only_if_changed: true`: `evolveSkipReason()` and `newestLearning()` skip empty runs.
2. **Objective friction logs (`state/feedback.md`):** Before every work run, `writeAgentFeedback()` summarizes the last 14 days of **telemetry** (automatic hub counts of what happened)—user questions asked, auto-closed nag tasks (`max_asks_per_task: 2`), rejected duplicate `outbox/*.json` proposals, blocked tools, and limit stops. Agents read those numbers at startup.
3. **Fingerprint-checked skill mirrors (`hub/skills.mjs`):** `syncSkillsIn()` copies `shared/skills/` and the agent's `skills/` into `.claude/skills/` and `.agents/skills/`, injects a `> **Read-only copy**` pointer back to `skills/<name>/SKILL.md`, and takes a **SHA-1** (file fingerprint) hash of each file. After the run, `syncSkillsOut()` compares against that run-start snapshot so a shared skill updated mid-run doesn't freeze as a stale per-agent copy.
4. **Local-only git history (`hub/gitlog.mjs`):** After each run, `commitAgent()` creates a **diff** (line-by-line change record) commit inside that agent's folder and `shared/` with `core.fsmonitor=false` and an empty `core.hooksPath`, never pushing to any remote server.

## The production scorecard: 32 skills across 11 open desks

Here is where the 11 open desks stand on December 17, 2026 (`team-status.md` and per-agent `state/feedback.md`), alongside the main workflow changes they made:

| Agent | Skills | Verified volume / cadence | Key self-evolution change |
|---|---:|---|---|
| **Learner** | 13 | 136 done (7d), 103 digests | Added code-run checks on math derivations |
| **Writer** | 4 | 12 done (14d), 1 evolve pass | Added `accessible-technical-writing`, word/char scripts |
| **Research** | 3 | 67 done / 5 failed (14d), 4 passes | 0 questions, 0 blocks; mid-scaffold recovery guards |
| **Dev** | 3 | 5 done (7d) | Codified mobile WebView-safe HTML export |
| **Career** | 2 | 19 done (7d), 18 done (14d pass) | Cut 48 user questions via declarative verify-notes |
| **Scout** | 2 | 10 done (7d), 9 limit stops (14d) | Batched `curl.exe` in `.mjs`; demoted noisy feeds |
| **Chief** | 2 | 8 done / 1 failed (7d) | Snapshot-based delegation and status tracking |
| **Random** | 1 | 20 done (7d) | Pivoted `AGENTS.md` / `modes.md` to fact-hunting |
| **Buzz** | 1 | 92 chat turns, 2 tasks (7d) | Adapted to Tenglish and mobile-first analogies |
| **Coach** | 1 | 1 done (7d) | Reusable interview/DSA drill workflow |
| **Buzzkill** | 0 | `#team` reply desk | Deadpan edge-case pushback on Buzz |

*(Plus `shared/skills/skill-craft`, inherited by every agent.)*

## What actually changed in real runs

Numbers only matter when they fix real friction. Almost every useful self-edit fell into three practical buckets:

### 1. Killing approval nag loops

Early on, agents treated tiny uncertainties as a reason to pause and end reports with `?`. Once `state/feedback.md` exposed those counts—and `max_asks_per_task: 2` began auto-closing repetitive nag threads—agents rewrote their rules.

**Career** is the clearest case: across **18 tasks**, it logged **48 user questions** in `state/feedback.md`. It rewrote `AGENTS.md`, `modes.md`, and `skills/resume-tailoring/SKILL.md` to ban `?` prompts in hub reports and write declarative `## Omitted / verify before submitting` notes instead.

Inside **Writer**, `agents/writer/state/feedback.md` shows **12 done, 0 failed, 0 user questions, and 0 blocked actions** over 14 days. Even before its first scheduled `evolve` pass ran (`Last self-improvement pass: 18h ago`), Writer fixed mistakes right after tasks: missing a 270-character post limit by 4 characters (`274`) led to programmatic Node length checks in `skills/x-threads/SKILL.md`, plain-text rules in `skills/linkedin-posts/SKILL.md`, and dual prose/total word checks in `skills/blog-drafts/SKILL.md`.

### 2. Replacing brittle shell commands with small scripts

Windows PowerShell quoting and flaky feeds broke early runs more often than bad model reasoning did.

**Scout** stopped fighting inline PowerShell quoting and timeouts by batching `curl.exe` calls inside `.mjs` scratch scripts, while demoting Remotive feeds that produced zero matches. **Learner**—the busiest desk at **136 tasks** in 7 days and **13 skills**—added self-checks that execute code on math derivations instead of eyeballing them. **Dev** turned **5 tasks** into **3 skills**, locking in CSS and `localStorage` guards so exported HTML renders cleanly inside mobile Telegram **WebViews** (embedded in-app browsers).

### 3. Adding recovery guards and pivoting on user feedback

High volume without guardrails creates quiet drift. **Research** completed **4 `evolve` passes across 67 done tasks** (14d) with **0 user questions** and **0 blocked actions**, adding **recovery guards** (cleanup and checkpoint checks for partial **scaffolding**, or starter code setups) when multi-step experiments fail partway through.

Feedback also reshaped agent personas:
- **Random** rewrote its `AGENTS.md` and `modes.md` to shift from generic coding labs to surprising, verified fact-hunting.
- **Buzz** tuned its voice across **92 chat turns**, leaning into **Tenglish** (Telugu mixed with English) phrasing and visual analogies built for quick phone reading.

## Where self-evolution hits a wall: upstream errors and credit caps

It is tempting to assume a self-updating skill loop makes an agent team bulletproof. It doesn't.

Even with healthy skills and zero blocked tool calls, **Research logged 5 failed/stopped tasks and 7 limit stops** over 14 days (`transient` errors on nightly sessions in `state/feedback.md`, plus one `agy` run failing with `ERROR: Your AI credits balance is too low to continue` while `38%` weekly and `100%` 5-hour quota still showed left). Over the same window, **Scout hit 9 limit stops** (`transient` errors) and **Chief hit 5 limit stops** (`1` failed/stopped).

Those failures are not prompt bugs, and no `evolve` pass can fix them. When the **API** (the remote AI model service) drops connections or rejects credits, rewriting `AGENTS.md`, `modes.md`, or `SKILL.md` changes nothing.

That boundary is the sharpest lesson: **self-evolution improves what happens inside a healthy run—prompts, scripts, checks, and question discipline—but runner health checks, failover, and retries must handle upstream outages.**

## Four design rules worth stealing

- **Feed agents objective friction counts.** `state/feedback.md` puts hard counts of questions, denials, and duplicate rejects in front of the agent before it acts.
- **Store skills as plain Markdown with a run-start hash.** Keeping `SKILL.md` in git makes regressions easy to inspect, and `syncSkillsIn()`/`syncSkillsOut()` prevents cross-CLI drift.
- **Fix skills right after mistakes, not only on schedule.** Writer's first three skills all came from immediate post-task fixes before any scheduled `evolve` pass ran.
- **Separate prompt learning from runner reliability.** Skills solve quoting bugs and nag loops; runner failover and backoff solve API errors and quota limits.

## Sources

- Hub self-evolution, skill mirroring, feedback snapshots, scheduler & local git commits: `hub/hub.mjs`, `hub/skills.mjs`, `hub/snapshot.mjs`, `hub/scheduler.mjs`, `hub/gitlog.mjs`, `config.json`
- Team snapshot & per-agent telemetry: `agents/chief/state/team-status.md`, `agents/writer/state/feedback.md`, `agents/career/state/feedback.md`, `agents/research/state/feedback.md`, `agents/scout/state/feedback.md`
- Agent evolution logs & skills: `agents/writer/lessons.md`, `agents/writer/skills/CHANGELOG.md`, `agents/random/AGENTS.md`, `agents/buzz/lessons.md`
- Author site & GitHub: [kprsnt.in](https://kprsnt.in) · [github.com/kprsnt2](https://github.com/kprsnt2)
