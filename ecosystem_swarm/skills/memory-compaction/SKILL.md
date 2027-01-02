---
name: memory-compaction
description: Exact retention rules for compacting ecosystem_swarm/memory.md under 4,000 words, rotating dated bullets into memory_archive/YYYY-MM.md, and keeping lessons.md bounded.
---

## When to use
During `update_swarm_memory()`, auto-evolve runs, or whenever answering questions about AI Eco's 4,000-word memory ceiling and compaction retention policy.

## Procedure
1. **Trigger thresholds**: compact deterministically when `memory.md` exceeds `4,000` words, dated bullets under `Learned Engineering Patterns` exceed `12`, or `consolidate=True` / auto-evolve runs.
2. **Keep permanent rules untouched**: preserve all numbered/non-dated lines under `Learned Engineering Patterns` plus Architecture, Constraints, Bottlenecks, and Weekly Focus sections.
3. **Deduplicate dated bullets**: collapse exact duplicate `- **YYYY-MM-DD**: ...` lines to one copy.
4. **Retain newest 10**: sort unique dated bullets newest-first by ISO date and keep at most `10`.
5. **Hard-ceiling fallback**: if total words still exceed `4,000`, evict remaining dated bullets oldest-first and flag `over_budget_permanent` in `state/feedback.md` if non-dated sections alone exceed `4,000` words.
6. **Archive losslessly**: append evicted dated bullets (deduplicated) to `ecosystem_swarm/memory_archive/YYYY-MM.md`.
7. **Exception lookup without recency bias**: query `lessons.md` and `memory_archive/` with plain BM25 (no recency boost) and strip `key=value` metadata tokens first.

## Pitfalls
- Compaction is deterministic rule-based deduplication, sorting, truncation, and archival — NOT LLM summarization.
- Never let `lessons.md` grow unbounded; cap at `MAX_LESSONS = 15` (top 8 injected into prompts) and promote `>= 2x` repeats into skills.

Last updated: 2026-12-20: initial seed documenting exact implemented retention rules.
