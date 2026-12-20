---
name: skill-craft
description: Meta-skill for creating, updating, merging, validating, and retiring compact swarm skills under ecosystem_swarm/skills/.
---

## When to use
Whenever an auto-evolve pass or weekly council session reviews `ecosystem_swarm/lessons.md`, `state/feedback.md`, or existing skills.

## Procedure
1. **Update before create**: extend an existing skill before adding a new directory.
2. **Promote repeated lessons**: when a lesson key appears `>= 2` times in 14 days inside `state/feedback.md`, add a crisp rule or pitfall to the matching skill.
3. **Keep skills compact**: one procedure per skill, strictly under 150 lines, with YAML frontmatter (`name` matching folder, trigger-rich `description`) and a `Last updated:` line.
4. **Never edit immutable guardrails**: safety, privacy, schema, and ground-truth Python rules live outside `skills/`.
5. **Log every change**: append a dated one-line entry to `ecosystem_swarm/skills/CHANGELOG.md` and pass `validate_skills()` before committing.

## Pitfalls
- Avoid copying raw logs or long prose into skills; link out to `memory_archive/` or `daily_views/`.
- Never store secrets, tokens, or local absolute paths inside any `SKILL.md`.
- If validation fails after editing a skill, roll back immediately to the prior text.

Last updated: 2026-12-20: initial seed adapted from pRAshAgents skill-craft pattern.
