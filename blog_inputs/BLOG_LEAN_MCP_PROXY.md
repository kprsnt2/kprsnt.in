# 🪶 Lean MCP: 96% Fewer Tool Tokens, No Sandbox Required

### *My MCP servers could fill the context window before I asked a single question. So I put one small proxy in front of all of them, then measured where it helps — and where it doesn't.*

*Published: December 30, 2026 | Reading Time: ~8 minutes*

---

## The Problem With Connecting Every MCP Server

MCP makes it easy to plug tools into an AI app: files, Git, GitHub, a database, your own website. The bill arrives in tokens.

- **Before you type anything**, many setups send the model every tool's name, description and input schema.
- **Every tool call** pushes its raw result back through the model — 600 SQL rows, a 200-commit `git log`, a log full of retries — and it stays in the conversation for every later turn.

I connected 11 real MCP servers. Their 162 tool definitions alone came to **40,435 tokens**.

So I built [lean-mcp-proxy](https://github.com/kprsnt2/lean-mcp-proxy): one local MCP server that sits in front of all the others. MIT licensed, about 1,700 lines of Python, no sandbox.

---

## The Setup: 5 Tools Instead of 162

```
MCP client  <-->  lean-mcp-proxy  <-->  filesystem, git, GitHub, Notion, ...
(sees 5 tools)    names · DISTINCT · tables · LIMIT · totals
```

| Tool | What it does |
|------|--------------|
| `search_tools` | BM25 keyword search, the fallback when there are too many names to list |
| `describe_tool` | One tool's input schema. Its `name` field lists **every** tool |
| `call_tool` | Runs a tool, then shrinks the result |
| `call_readonly_tool` | The same, only for tools their server marks read-only |
| `load_full_result` | Reads more of a shortened result: filter, sort, total, grep, page |

You give it the same `mcpServers` block you already use, and point your app at the proxy.

---

## Part 1 — Tool Definitions

| What is in context | Tokens | Saved |
|--------------------|-------:|------:|
| All 162 tools, loaded directly | 40,435 | — |
| **Proxy, with all 162 names** | **1,528** | **96%** |
| After reading 5 tools | 2,710 | 93% |
| After reading 10 tools | 3,893 | 90% |

It holds up on much bigger setups. The community [Microsoft 365 server](https://www.npmjs.com/package/@softeria/ms-365-mcp-server) with all 392 tools goes from **514,248 to 3,608 tokens**. (It also has a discovery mode of its own, which is leaner if it is the only server you use.)

### The insight

Hiding schemas raises one worry: will the model still pick the right tool? With every name listed, Claude Haiku picked correctly for **46 of 47** everyday requests like "get rid of the old temp file". With keyword search only, it got 42 of 47.

**Names are cheap. Schemas are expensive.** So the proxy lists the names and loads a schema only when it is needed.

---

## Part 2 — Tool Results: Shrink First, Cut Last

Truncating is the easy answer and the risky one: the model can't see what was thrown away. So the proxy goes in three steps.

**1. Lose nothing.** Identical rows are merged with a count, and JSON records become columns and rows, so each key is written once:

```
[{"city":"Pune","status":"paid"},{"city":"Chennai","status":"pending"}, ...]

→ {"columns":["city","status"],"rows":[["Pune","paid"],["Chennai","pending"], ...]}
```

On test data this took 30 rows from 572 to 272 tokens, and 100 rows from 1,902 to 832. Both were then small enough to send whole.

**2. Preview, with totals.** Still over about 2,000 tokens? The model gets the first 10% of rows, or the first and last 5% of lines, because errors live at the end. A preview also stops at about 2,000 tokens, by the proxy's own rough count, so a very large result shows less than that. Rows also come with totals over **all** of them:

```
[Over all 600 rows: city Pune=200, Chennai=200, Hyderabad=200; status pending=300, paid=300]
```

**3. Answer without loading.** The full result stays in memory under a `result_id`. For analytics, the model asks for a `GROUP BY` instead of reading rows:

```json
{"result_id": "r_1a2b3c4d", "group_by": ["city"], "stats": ["sum:total"], "sort": "-total", "limit": 5}
```

The proxy does the arithmetic. It can also filter (`where: ["status=failed"]`), keep only some fields, or grep. Loading a whole large result needs your OK first.

| Tool result | Direct | Proxy | Saved |
|-------------|-------:|------:|------:|
| SQL, 600 rows | 11,402 | 609 | 95% |
| SQL, 600 rows with 6 distinct values | 7,802 | 100 | 99% (nothing lost) |
| `git log`, 200 commits | 15,913 | 1,739 | 89% |
| 133 KB Python source file | 30,899 | 1,880 | 94% |
| Log full of retries (synthetic) | 24,439 | 450 | 98% |

### The insight

Apart from the second row, these are previews, which means partial data. The saving is real only if the preview or a small follow-up answers the question. Often it can: counting those 600 rows by city and status costs **73 tokens**.

---

## Part 3 — A Real Lookup on My Own Portfolio Server

My site has an MCP server with 17 tools (`kprsnt.in/api/mcp`). I replayed a candidate lookup: profile, skills, resume and hiring evidence, then three drill-downs — experiences, the first 6 projects and the quantified proof points.

| Metric | Direct MCP | lean-mcp-proxy |
|--------|-----------:|---------------:|
| Tool calls | 4 | 11 |
| Model turns | 2 | 4 |
| Tool definitions | 2,027 | 721 |
| Call inputs | 47 | 233 |
| Call outputs | 11,463 | 4,230 |
| **Context at the end** | **13,537** | **5,184 (62% less)** |
| **Input tokens added up over all turns** | **15,564** | **10,568 (32% less)** |

The big payloads shrank the most: `get_my_resume` went from 4,188 to 486 tokens, and `get_hiring_evidence` from 6,319 to 720.

The proxy's own overhead in this run was about 2 ms per call, and about 0.6 s extra at startup.

### The insight

**"62% smaller context" and "32% fewer input tokens" describe the same run.** Each extra turn re-sends the conversation. With prompt caching the re-sent part is cheaper, so the real cost saving lands between the two numbers.

All four tools can be called without arguments. A model that skips `describe_tool` for them needs only 3 turns, and saves about 48% of input tokens instead of 32%.

---

## Part 4 — Servers Behind a Password or a Sign-In

**API key or password:** put it in a header. `${NAME}` is read from the environment, so the secret stays out of the file.

```json
"reports": {"url": "https://reports.example.com/mcp", "headers": {"Authorization": "Bearer ${REPORTS_TOKEN}"}}
```

**Browser sign-in (OAuth):** add the server's `url`, then sign in once from a terminal.

```bash
uvx --from git+https://github.com/kprsnt2/lean-mcp-proxy lean-mcp-proxy login /path/to/servers.json office
```

You sign in on the service's own page. The proxy saves the token in `~/.lean-mcp-proxy/` and renews it. The model never sees it.

Some sign-in services won't let new apps register themselves. Then you need a client ID that allows `http://localhost:33418/callback`. **Honest status: so far I have tested sign-in only against a stand-in service.**

---

## Round 2: What the Reviews Caught

I asked Gemini and another AI agent to tear into the first version, then kept taking suggestions. Fair hits, all fixed:

| Problem | Fix |
|---------|-----|
| A preview could slice nested JSON mid-word | Previews stay valid JSON, with each cut marked |
| Log lines differing only by timestamp weren't merged | Merged, with a count and the last time |
| Only the start of a log was shown, hiding the error | Start **and** end |
| Loading more was all or nothing | Read just the part you need |
| Nothing could total a large result | Lossless tables and `group_by` totals |

---

## Where It Costs You (The Honest Trade-Off)

- **Some clients already do this.** Codex and Claude Code load tools on demand. In a scripted one-question test, the proxy made Codex use **6% more** input tokens on its default model, and 21% less on `gpt-5.5`. On the default model, a one-line Codex setting (`tool_output_token_limit = 2000`) beat the proxy.
- **More turns.** Describe, call, drill down.
- **Your server may already filter.** My `get_my_resume` tool takes a `section` argument. A model that uses it gets a smaller result with no proxy at all.
- **Coarser approvals.** Your app sees `call_tool` and `call_readonly_tool`, not each real tool. Hide destructive ones with `exclude`.
- **Partial data stays partial.** Totals cover only what the server returned. One page of 100 rows gives totals of that page.
- **Tools only.** No resources or prompts, and the tool list is read once at startup.

---

## And What About Code Mode?

[Cloudflare](https://blog.cloudflare.com/code-mode/), [Anthropic](https://www.anthropic.com/engineering/code-execution-with-mcp) and [Pi 1.0](https://thenewstack.io/pi-agent-mcp-codemode/) attack the same problem by letting the model write code that calls tools inside a sandbox. For long chains — call 20 tools, loop, join — that is the stronger design, and it needs fewer turns.

lean-mcp-proxy makes a smaller bet: a few fixed operations (`where`, `fields`, `group_by`, `sort`, `grep`) instead of running code. You get no loops and no joins. You also get no sandbox to secure, and it plugs into any client that can start a local MCP server.

---

## What This Actually Proves

### 1. The tool list is the easy win.
162 tools went from 40,435 to 1,528 tokens, and the model still picked well.

### 2. Shrink before you cut.
Tables and DISTINCT lose nothing. Totals answer questions without sending rows.

### 3. Count every turn.
A 62% smaller context was 32% fewer input tokens. Measure the whole conversation, not the last message.

### 4. Check your client first.
If it already loads tools on demand and cuts long output, a proxy can add overhead instead of removing it.

---

## Try It

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). Move your `mcpServers` block into `servers.json`, then point your app at the proxy.

Claude Desktop:

```json
{
  "mcpServers": {
    "lean": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kprsnt2/lean-mcp-proxy", "lean-mcp-proxy", "/full/path/to/servers.json"]
    }
  }
}
```

Claude Code:

```bash
claude mcp add lean -- uvx --from git+https://github.com/kprsnt2/lean-mcp-proxy lean-mcp-proxy /path/to/servers.json
```

Code and docs: [github.com/kprsnt2/lean-mcp-proxy](https://github.com/kprsnt2/lean-mcp-proxy)

---

## The One-Line Summary

**Make the model read only what it needs — then check that your client wasn't already doing that.**

---

*Methodology note: token counts use the `o200k_base` tokenizer and are estimates for other models. The portfolio-server run used lean-mcp-proxy 0.3.0 (commit `72d17a5`) with a copy of the server run locally from the site's repository. Its calls were scripted, not chosen by a live model, and the counts leave out the question and the answer. Timings are from a cloud Linux container. The tool-picking tests were single runs, with requests written by the code's authors. The proxy was tested with the MCP Python SDK client and Codex CLI.*

*— Built with ❤️, Claude as a coding partner, and a few tough reviews*
