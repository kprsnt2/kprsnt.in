# Why I Built pRAsh Agents as a Zero-Dependency Node.js Hub Instead of Another Prompt Chain

> How a local Node.js dispatcher, real coding CLIs, safety tripwires, and a phone-ready Telegram bridge run a 12-agent personal team on one Windows laptop.

Most multi-agent side projects break in the same way: someone glues three AI calls together in a script until a usage limit hits, a file edit hangs, or one giant chat history forgets what it started doing.

**In plain English:** Think of a good newsroom instead of one frantic intern. When I built **pRAsh Agents** to run on my own laptop—studying AI engineering, tracking job applications, drafting posts for [kprsnt.in](https://kprsnt.in), and running background research—I wanted a quiet office manager I could message from my phone. Each specialist sits at their own desk with clear rules, a shared bulletin board, and real tools they already know how to use.

Rather than importing dozens of frameworks, pRAsh Agents uses **zero-dependency** (built with no third-party packages) Node.js built-ins (`node:http`, `node:fs`, `node:child_process`, `node:crypto`), verified by `17` test suites in `hub/tests/*.test.mjs`.

## Why a local hub + real CLIs beats prompt chains

Instead of rebuilding file editors, shell tools, and memory trimming inside custom loops, `hub/runners.mjs` launches real **headless** (background, screen-free) **CLI** (command-line interface) coding tools inside each agent's own folder (`agents/<key>/`):

- **Claude Code (`claude`)**: run with `-p --output-format stream-json --verbose --permission-prompts none` and an external `--settings` policy file.
- **Antigravity (`agy`)**: run with `--output-format stream-json --mode accept-edits -p`.

Both tools stream **NDJSON** (one structured JSON event per line), which `createParser()` in `hub/runners.mjs` converts into one shared format:

```text
claude stream-json ─┐
                    ├─▶ { session | text | tool | tool_error | denied | usage | result }
agy stream-json    ─┘
```

Wrapping real CLIs as a thin **dispatcher** (a central scheduler and message router) buys three things fragile prompt chains rarely handle:

1. **Automatic quota failover (`hub/usage.mjs`)**: Claude reports 5-hour and 7-day usage via `rate_limit_event`, while the worker periodically polls `agy usage`. In live `config.json`, when Claude crosses `claude_pause_at_5h: 0.95` or `claude_pause_at_7d: 0.9`, `on_claude_limit: "agy"` routes eligible tasks to `agy` (with `agy_pause_below_remaining: 0.05` as the floor) and returns to Claude after the window resets.
2. **Separate concurrency lanes (`hub/worker.mjs`)**: Work tasks (`max_parallel: 2`) and chat replies (`max_parallel: 3`) run in separate pools. Pausing background jobs never freezes chat, and a quick question never waits behind a 30-minute research run.
3. **A zero-webhook Telegram bridge (`hub/telegram.mjs`)**: Instead of exposing your laptop to the open internet, the hub uses **long polling** (repeatedly checking `https://api.telegram.org` `getUpdates` without an open port), pairs only via a 6-digit `/pair <code>`, attaches inline `Approve` / `Dismiss` / `Retry` buttons, routes swipe-replies to the right thread, and sends generated files marked with `SEND_FILE:`.

## Architecture at a glance

```text
  Web UI (127.0.0.1:8790) ──┐
  Remote LAN / Tunnel (8799)├──▶ conversation.mjs + router.mjs ──▶ worker.mjs
  Telegram (long polling)  ─┤                                        │
  CLI (hub/cli.mjs)        ─┘                                        ▼
                                                        ┌────────────────────────┐
     gitlog.mjs ◀── skills.mjs ◀── outbox/*.json ◀──────┤ claude / agy in        │
     (local git)    (SKILL.md)     (handoffs, hires)    │ agents/<key>/          │
                                                        │ + PreToolUse guards    │
                                                        └────────────────────────┘
```

The 12-agent roster covers core desks—`chief`, `learner`, `career`, `writer`, `scout`, `research`, `random`, and `buzz`, plus an isolated security workspace and three agents hired later (`buzzkill`, `coach`, `dev`). Every agent owns a folder with its manual (`AGENTS.md`), mode prompts (`modes.md`), `skills/`, `lessons.md`, `inbox/`, and `outbox/`.

## How room routing turns chat into structured work

Messages live in append-only **JSONL** (newline-separated JSON log) files (`data/rooms/*.jsonl` via `hub/rooms.mjs`): one shared `#team` room plus one private `dm-<agent>` room per agent.

When you post in `#team`, `hub/router.mjs` and `hub/conversation.mjs` decide **who** replies and whether it becomes a **chat reply** or a **background task**:

- **Explicit prefixes win**: Leading `@agent` tags (including aliases like `@boss`, `@jobs`, `@learn`) and `/mode` flags (like `/blog` or `/tune`) override heuristics.
- **Links and punctuation route the rest**: Job-board links go to `career`, bare links go to `learner`, and ending with `?` forces a quick chat discussion instead of launching a work run.
- **Unaddressed uploads keep context**: If you type *"help me polish my resume"* and drop two PDFs without a caption, `previousUserText()` checks the past 30 minutes and sends them to `career`; otherwise `chief` triages them.
- **Bounded agent chatter**: Agents can `@mention` each other in `#team`, capped at `max_agent_hops: 4`. A `waiting` map gives the asker one wrap-up turn after replies arrive, while `chime_in` (`buzz`) and `responds_to` (`buzzkill`) run at `hops: 0` so two chatty agents cannot loop forever.
- **Outbox handoffs with 30-day dedupe**: Longer follow-ups go into `outbox/*.json`. Before queuing, `hub/lib/dedupe.mjs` checks the last 30 days—stripping tracking parameters, normalizing `arxiv.org/abs` vs `pdf` links, and comparing title words—so agents never re-queue identical work.

## Safety guards: boundaries have to live outside the prompt

Because agents browse untrusted web pages, polite rules in a prompt are not enough. A **prompt injection** (hidden instructions planted inside a webpage) could trick an agent into reading private keys or altering its own permissions.

`hub/policy.mjs` enforces walls outside each agent's folder:

1. **External `--settings` files**: Before a Claude Code run, the hub writes `data/runtime/<agent>.claude-settings.json` outside `agents/<key>/` and passes `--setting-sources project,local` (`isolate_user_settings`), so agents cannot loosen their rules or load personal `~/.claude` hooks.
2. **Cross-workspace isolation**: `protectedPathRules()` blocks reading/writing `data/` (tokens, access keys, task logs), blocks editing `hub/`, `config.json`, `shared/`, `.git/`, and other agents' folders, blocks reading credential directories (`.ssh`, `.aws`, `.kube`, `.docker`), and locks sensitive workspaces behind read-and-write denials.
3. **Constructive `PreToolUse` tripwires (`hub/guards/workspace-guard.mjs`)**: **PreToolUse** (a check run right before a tool executes) inspects `Bash`, `PowerShell`, and `WebFetch` calls. It blocks writes to `data/`, `.git/hooks`, `.git/config`, and git program-running keys (`core.fsmonitor`, `core.hooksPath`, `diff.external`), blocks `WebFetch` to hub ports (`8790`/`8799`) or private **LAN** (local network) addresses, and redirects `.claude/skills/` edits to `skills/<name>/SKILL.md`.
4. **Fail-closed custom hooks**: Any stricter `PreToolUse` guard configured on a desk is invoked as `node ... || exit 2`, so even a hook crash **fails closed** (blocks the action instead of letting it slip through).

## Auto-evolve and `mirror_from`: learning without leaking

Agents should improve with experience without crossing permission walls. Three hub modules (`hub/hub.mjs`, `hub/skills.mjs`, `hub/scheduler.mjs`) handle that safely:

- **Skill mirroring (`syncSkillsIn()` / `syncSkillsOut()`)**: Before each run, the hub copies `shared/skills/` plus the agent's `skills/` into `.claude/skills/` and `.agents/skills/`, adds a `> **Read-only copy**` pointer back to `skills/<name>/SKILL.md`, and takes a **SHA-1** (file fingerprint) snapshot. After the run, `syncSkillsOut()` compares hashes against that run-start snapshot and writes real edits back without the banner.
- **Shared evolution clock and git trail**: `EVOLVE_DEFAULTS` (`after_tasks: 8`, `min_hours: 24`, `max_days: 7`) shares one clock with weekly `evolve` schedules (`only_if_changed: true` via `newestLearning()`). Before runs, `hub/snapshot.mjs` writes 14 days of friction counts into `state/feedback.md`, and `hub/gitlog.mjs` saves local-only commits (`core.fsmonitor=false`, empty `core.hooksPath`) without ever pushing.
- **Selective read-only sharing (`mirror_from`)**: Instead of letting agents browse each other's folders, `mirrorSources()` wipes and rebuilds `<agent>/sources/<from-agent>/` before each run (text files up to 300 KB, capped at 400 per source and 1,500 total). For example, `writer` receives `learner`'s digests and `labs`, while `scout` reads `learner`'s `curriculum.md` and `career`'s `profile/preferences.md`. It skips a `NEVER` directory list (`.git`, `node_modules`, `inbox`, `outbox`, `src`, `evidence`, `findings`, `state`), enforces `only` file allowlists, and ignores **symlinks** and **Windows junctions** (folder shortcuts that could point outside the sandbox) via `st.isSymbolicLink()`.

## Real bugs fixed on Windows

A lot of `hub/` exists because real runs broke first:

- **Bare denials stall autonomy.** Agents trying to edit `.claude/skills/<name>/SKILL.md` hit a plain denial and asked the user for permission. Adding the inline pointer *plus* a constructive redirect in `workspace-guard.mjs` stopped those pauses.
- **Skill sync needed a run-start baseline.** Diffing against *live* `shared/skills/` caused mid-run shared updates to look like agent edits and freeze as stale overrides; hashing at `syncSkillsIn()` solved it.
- **Windows CLIs have sharp edges.** Claude Code permission rules on Windows require lowercase `//c/workspace/...` (`//C:/workspace/...` failed silently). `agy` rejects `-p` text starting with `-` (fixed by prefixing `Task:\n`), prompts over `24,000` characters spill into `.hub/prompt-*.md`, and `writeFileAtomic()` retries `EPERM`/`EBUSY`/`EACCES` renames against Windows file locks.
- **Scrub child environments and cap nagging.** `cleanChildEnv()` strips `CLAUDECODE` session variables and `TELEGRAM_BOT_TOKEN` before spawning CLIs, while `max_asks_per_task: 2` closes repetitive loops so agents pick sensible defaults.

## Sources

- Project documentation & configuration: `AGENTS.md`, `README.md`, `config.json`
- Core hub, routing & concurrency: `hub/hub.mjs`, `hub/runners.mjs`, `hub/router.mjs`, `hub/rooms.mjs`, `hub/conversation.mjs`, `hub/worker.mjs`, `hub/lib/dedupe.mjs`, `hub/lib/util.mjs`
- Guards, skills, usage, git history & Telegram: `hub/policy.mjs`, `hub/guards/workspace-guard.mjs`, `hub/skills.mjs`, `hub/scheduler.mjs`, `hub/snapshot.mjs`, `hub/gitlog.mjs`, `hub/usage.mjs`, `hub/telegram.mjs`
- Author site & GitHub: [kprsnt.in](https://kprsnt.in) · [github.com/kprsnt2](https://github.com/kprsnt2)
