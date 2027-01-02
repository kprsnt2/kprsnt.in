---
name: ground-truth-audit
description: Verification rules for GitHub Scout dev logs, commit SHA grounding, active repo headers, bot/shallow commit filtering, and zero-fabrication audits.
---

## When to use
Before drafting, auditing, retrying, or publishing any AI Eco daily dev log or swarm summary citing commits, repos, or model health.

## Procedure
1. **Verify every commit SHA**: cite only 7-40 char hex SHAs present in `recent_commits` from the current run window.
2. **Verify every project section**: only include `### Project:` headers for repositories listed in `active_repos_touched`.
3. **Ignore bookkeeping commits**: filter out `🤖 Auto-update` commits, `github-actions[bot]`, and shallow-clone boundary commits.
4. **Retry once, then refuse**: if `audit_scout_draft()` flags unverified refs, record a lesson key, retry once at `temperature=0.3`, and block publishing if any unverified ref remains.
5. **Track actual model used**: log the model/provider that served the run in `state/runs.jsonl` rather than assuming the configured default ran.

## Pitfalls
- Do not fabricate file counts, benchmark deltas, or salary estimates missing from measured run data.
- Keep clichés listed in `BANNED_BLOG_CLICHES` out of generated prose.

Last updated: 2026-12-20: initial seed capturing AI Eco Scout verification rules.
