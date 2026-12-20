"""
Self-evolution primitives adapted from pRAshAgents for AI Eco.

Kept intentionally lightweight and stdlib-only for a GitHub Actions Python swarm:
- Hybrid memory compaction with lossless monthly archival (no silent drops)
- Archive exception lookup without recency bias
- Compact skill library (YAML frontmatter, <150 lines, progressive disclosure, validator)
- File-based outbox handoffs with schema checks and double deduplication
- Run history JSONL (recording actual model/provider used), feedback & team-status snapshots
- Single-clock auto-evolve trigger (after_tasks / min_hours / max_days / only_if_changed)
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

MAX_MEMORY_WORDS = 4000
MAX_MEMORY_DATED_BULLETS = 12   # compact proactively once dated bullets exceed this
MAX_MEMORY_KEEP_BULLETS = 10    # keep the 10 newest unique dated bullets
MAX_SKILL_LINES = 150
MAX_RUN_HISTORY = 120
MAX_OUTBOX_PER_RUN = 10
DEDUPE_WINDOW_DAYS = 30
MAX_OUTBOX_PROCESSED_KEEP = 60

PATTERNS_HEADER = "## 💡 Learned Engineering Patterns"

EVOLVE_DEFAULTS = {
    "after_tasks": 7,
    "min_hours": 24,
    "max_days": 7,
}

ALLOWED_AGENTS = frozenset({
    "scout", "dashboard", "portfolio", "mcp", "docs",
    "readme", "pruner", "critic", "trend", "cosmic", "council",
})

ALLOWED_OUTBOX_TYPES = frozenset({"proposal", "coaching", "follow_up", "audit"})

_TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source",
})

_DATED_BULLET_RE = re.compile(r"^- \*\*(\d{4}-\d{2}-\d{2})\*\*:\s*(.+)$")
_URL_RE = re.compile(r"https?://[^\s)>\]\"']+")
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-]{1,}")
_KEBAB_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,48}$")
_SECRET_RE = re.compile(r"(?:sk-[A-Za-z0-9_\-]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_\-]{20,})")
_ABS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\Users\\|/Users/|/home/[a-zA-Z0-9_\-]+/)")
_KV_META_RE = re.compile(r"\b[a-z_]+=[a-z0-9_\-.:/]+\b", re.IGNORECASE)

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "that", "the", "this", "to", "with",
})


def _now_utc(now: Optional[datetime] = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _parse_iso(ts: str) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ── 1. Hybrid Memory Compaction & Lossless Archival ─────────────────────

def should_compact_memory(content: str, max_words: int = MAX_MEMORY_WORDS,
                          max_dated_trigger: int = MAX_MEMORY_DATED_BULLETS) -> bool:
    """True when memory exceeds the word ceiling or accumulates too many dated bullets."""
    if len((content or "").split()) > max_words:
        return True
    dated_count = 0
    in_patterns = False
    for line in (content or "").splitlines():
        if PATTERNS_HEADER in line:
            in_patterns = True
            continue
        if in_patterns and line.startswith("## "):
            break
        if in_patterns and line.startswith("- **20"):
            dated_count += 1
    return dated_count > max_dated_trigger


def compact_memory_text(
    content: str,
    max_words: int = MAX_MEMORY_WORDS,
    keep_bullets: int = MAX_MEMORY_KEEP_BULLETS,
) -> tuple[str, list[str], bool]:
    """Deterministically compact Learned Engineering Patterns in memory.md.

    Retention rules (exact, non-LLM):
    1. All non-dated lines (numbered permanent rules) and all other sections are kept untouched.
    2. Duplicate dated bullets (`- **YYYY-MM-DD**: ...`) are collapsed (exact match).
    3. Remaining dated bullets are sorted newest-first by ISO date and capped at `keep_bullets`.
    4. Evicted dated bullets are returned so the caller can archive them losslessly.
    5. If total words still exceed `max_words`, remaining dated bullets are evicted oldest-first.

    Returns `(compacted_text, archived_bullets, over_budget_permanent)`.
    """
    lines = (content or "").splitlines()
    out: list[str] = []
    in_patterns = False
    saw_patterns = False
    pattern_insert_idx: Optional[int] = None
    dated_bullets: list[str] = []
    permanent_rules: list[str] = []

    def _dedupe_sort(bullets: list[str]) -> list[str]:
        seen: set[str] = set()
        unique: list[str] = []
        for b in bullets:
            norm = b.strip()
            if norm and norm not in seen:
                seen.add(norm)
                unique.append(norm)
        unique.sort(reverse=True)
        return unique

    for line in lines:
        if PATTERNS_HEADER in line and not saw_patterns:
            saw_patterns = True
            in_patterns = True
            out.append(line)
            pattern_insert_idx = len(out)
            continue
        if in_patterns and line.startswith("## "):
            in_patterns = False
            out.append(line)
            continue
        if in_patterns:
            if line.startswith("- **20"):
                dated_bullets.append(line)
            elif line.strip():
                permanent_rules.append(line)
        else:
            out.append(line)

    if not saw_patterns or pattern_insert_idx is None:
        text = "\n".join(out)
        return text, [], len(text.split()) > max_words

    unique_bullets = _dedupe_sort(dated_bullets)
    kept = unique_bullets[:max(0, keep_bullets)]
    archived = unique_bullets[max(0, keep_bullets):]

    def _render(kept_list: list[str]) -> str:
        tail = out[pattern_insert_idx:]
        sep = [""] if tail and tail[0].startswith("## ") else []
        assembled = out[:pattern_insert_idx] + kept_list + permanent_rules + sep + tail
        return "\n".join(assembled)

    compacted = _render(kept)
    # Hard ceiling fallback: trim oldest remaining dated bullets if still over max_words.
    while kept and len(compacted.split()) > max_words:
        archived.append(kept.pop())
        compacted = _render(kept)

    over_budget_permanent = len(compacted.split()) > max_words
    return compacted, archived, over_budget_permanent


def archive_memory_bullets(swarm_dir: Path, bullets: list[str]) -> int:
    """Append evicted dated bullets into memory_archive/YYYY-MM.md without duplicates."""
    if not bullets:
        return 0
    archive_dir = swarm_dir / "memory_archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    grouped: dict[str, list[str]] = {}
    for b in bullets:
        m = _DATED_BULLET_RE.match(b.strip())
        bucket = m.group(1)[:7] if m else "undated"
        grouped.setdefault(bucket, []).append(b.strip())

    added = 0
    for bucket, lines in sorted(grouped.items()):
        path = archive_dir / f"{bucket}.md"
        existing = path.read_text(encoding="utf-8") if path.exists() else (
            f"# AI Eco Memory Archive — {bucket}\n\n"
            "*Dated bullets rotated out of `ecosystem_swarm/memory.md` during deterministic compaction.*\n"
        )
        existing_set = {ln.strip() for ln in existing.splitlines() if ln.strip()}
        new_lines = [ln for ln in lines if ln not in existing_set]
        if not new_lines:
            continue
        merged_body = existing.rstrip() + "\n" + "\n".join(new_lines) + "\n"
        _write_atomic(path, merged_body)
        added += len(new_lines)
    return added


def _plain_tokens(text: str) -> list[str]:
    """Tokenize text while stripping key=value metadata tokens (t3-override-lookup rule)."""
    cleaned = _KV_META_RE.sub(" ", (text or "").lower())
    return [t for t in _TOKEN_RE.findall(cleaned) if t not in _STOPWORDS]


def search_memory_archive(swarm_dir: Path, query: str, top_k: int = 3) -> list[dict]:
    """BM25 lookup over lessons.md + memory_archive/*.md with NO recency bias.

    Rare operational exceptions stay equally findable regardless of age.
    """
    q_tokens = _plain_tokens(query)
    if not q_tokens:
        return []
    docs: list[dict] = []
    lessons_path = swarm_dir / "lessons.md"
    if lessons_path.exists():
        for ln in lessons_path.read_text(encoding="utf-8").splitlines():
            if ln.strip().startswith("- **"):
                docs.append({"source": "lessons.md", "text": ln.strip()})
    archive_dir = swarm_dir / "memory_archive"
    if archive_dir.exists():
        for md in sorted(archive_dir.glob("*.md")):
            for ln in md.read_text(encoding="utf-8").splitlines():
                if ln.strip().startswith("- **"):
                    docs.append({"source": f"memory_archive/{md.name}", "text": ln.strip()})
    if not docs:
        return []

    tfs = [Counter(_plain_tokens(d["text"])) for d in docs]
    lens = [sum(tf.values()) or 1 for tf in tfs]
    avgdl = sum(lens) / len(lens)
    df: Counter[str] = Counter()
    for tf in tfs:
        df.update(tf.keys())
    n = len(docs)
    idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    scored: list[tuple[float, dict]] = []
    k1, b = 1.4, 0.75
    for idx, tf in enumerate(tfs):
        score = 0.0
        for t in q_tokens:
            f = tf.get(t, 0)
            if not f:
                continue
            denom = f + k1 * (1 - b + b * lens[idx] / avgdl)
            score += idf.get(t, 0.0) * f * (k1 + 1) / denom
        if score > 0:
            scored.append((round(score, 4), docs[idx]))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [{"score": s, **d} for s, d in scored[:top_k]]


# ── 2. Compact Skills Library (pRAshAgents skill-craft essence) ─────────

def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^\s*---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", text or "", re.DOTALL)
    if not m:
        return {}, text or ""
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, m.group(2)


def load_skills_index(swarm_dir: Path) -> list[dict]:
    """Load metadata + body for ecosystem_swarm/skills/<slug>/SKILL.md."""
    skills_dir = swarm_dir / "skills"
    if not skills_dir.exists():
        return []
    out: list[dict] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        if skill_md.is_symlink():
            continue
        raw = skill_md.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        slug = skill_md.parent.name
        out.append({
            "slug": slug,
            "name": meta.get("name", slug),
            "description": meta.get("description", ""),
            "path": skill_md,
            "raw": raw,
            "body": body.strip(),
            "lines": len(raw.splitlines()),
        })
    return out


def select_skills_for_context(swarm_dir: Path, query_text: str, max_skills: int = 2) -> list[dict]:
    """Pick up to `max_skills` whose name/description match query_text tokens."""
    q_tokens = set(_plain_tokens(query_text))
    if not q_tokens:
        return []
    scored: list[tuple[int, dict]] = []
    for sk in load_skills_index(swarm_dir):
        hay = set(_plain_tokens(f"{sk['slug']} {sk['name']} {sk['description']}"))
        overlap = len(q_tokens & hay)
        if overlap > 0:
            scored.append((overlap, sk))
    scored.sort(key=lambda x: (-x[0], x[1]["slug"]))
    return [sk for _s, sk in scored[:max_skills]]


def skills_prompt_block(swarm_dir: Path, query_text: str, max_skills: int = 2) -> str:
    """Progressive disclosure: compact index of all skills + body only for matches."""
    all_skills = load_skills_index(swarm_dir)
    if not all_skills:
        return ""
    lines = ["AVAILABLE SWARM SKILLS (index):"]
    for sk in all_skills:
        lines.append(f"- `{sk['slug']}`: {sk['description']}")
    matched = select_skills_for_context(swarm_dir, query_text, max_skills=max_skills)
    for sk in matched:
        lines.append(f"\nACTIVE SKILL `{sk['slug']}`:\n{sk['body'][:1600]}")
    return "\n".join(lines) + "\n"


def validate_skills(swarm_dir: Path) -> list[str]:
    """CI/pre-commit safety gate for self-evolved skill files."""
    errors: list[str] = []
    skills_dir = swarm_dir / "skills"
    if not skills_dir.exists():
        return errors
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        slug = skill_md.parent.name
        if skill_md.is_symlink():
            errors.append(f"{slug}: symlink skill files are disallowed")
            continue
        raw = skill_md.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        if not _KEBAB_RE.match(slug):
            errors.append(f"{slug}: directory name must be kebab-case")
        if meta.get("name") != slug:
            errors.append(f"{slug}: frontmatter name '{meta.get('name')}' != directory '{slug}'")
        if not meta.get("description"):
            errors.append(f"{slug}: missing frontmatter description")
        line_count = len(raw.splitlines())
        if line_count > MAX_SKILL_LINES:
            errors.append(f"{slug}: {line_count} lines exceeds cap of {MAX_SKILL_LINES}")
        if "Last updated:" not in body:
            errors.append(f"{slug}: missing 'Last updated:' footer")
        if _ABS_PATH_RE.search(raw):
            errors.append(f"{slug}: contains local absolute path")
        if _SECRET_RE.search(raw):
            errors.append(f"{slug}: contains potential secret token")
    return errors


def append_skill_changelog(swarm_dir: Path, entry: str, now: Optional[datetime] = None) -> None:
    date_str = _now_utc(now).strftime("%Y-%m-%d")
    path = swarm_dir / "skills" / "CHANGELOG.md"
    header = "# Swarm Skills Changelog\n\n*Every create, update, merge, or retire of a skill in `ecosystem_swarm/skills/`.*\n\n"
    existing = path.read_text(encoding="utf-8") if path.exists() else header
    _write_atomic(path, existing.rstrip() + f"\n- **{date_str}**: {entry.strip()}\n")


# ── 3. Outbox Handoffs & Double Deduplication ───────────────────────────

def normalize_url(url: str) -> str:
    parts = urlsplit((url or "").strip())
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = re.sub(r"/+$", "", parts.path)
    path = re.sub(r"/index\.html?$", "", path, flags=re.IGNORECASE)
    if "arxiv.org" in netloc:
        m = re.match(r"^/(?:abs|pdf|html)/([0-9]+\.[0-9]+)(?:v\d+)?(?:\.pdf)?$", path)
        if m:
            return f"arxiv:{m.group(1)}"
    query_pairs = sorted((k, v) for k, v in parse_qsl(parts.query) if k.lower() not in _TRACKING_PARAMS)
    return urlunsplit((scheme, netloc, path, urlencode(query_pairs), ""))


def _extract_urls(text: str) -> set[str]:
    return {normalize_url(u) for u in _URL_RE.findall(text or "")}


def _topic_tokens(title: str) -> set[str]:
    return set(_plain_tokens(title))


def canonical_request_key(item: dict) -> str:
    """Explicit dedupe_key wins; otherwise hash full normalized input (no 160-char trap)."""
    explicit = str(item.get("dedupe_key") or "").strip().lower()
    if explicit:
        return f"key:{explicit}"
    urls = sorted(_extract_urls(str(item.get("input") or "")))
    if urls:
        return f"url:{urls[0]}"
    norm = re.sub(r"\s+", " ", str(item.get("input") or "").strip().lower())
    digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
    return f"hash:{digest}"


def _validate_outbox_item(item: dict) -> Optional[str]:
    if not isinstance(item, dict):
        return "item is not a JSON object"
    to_agent = str(item.get("to_agent") or "").strip().lower()
    from_agent = str(item.get("from_agent") or "").strip().lower()
    item_type = str(item.get("type") or "proposal").strip().lower()
    title = str(item.get("title") or "").strip()
    inp = str(item.get("input") or "").strip()
    if to_agent not in ALLOWED_AGENTS:
        return f"unknown to_agent '{to_agent}'"
    if from_agent and from_agent not in ALLOWED_AGENTS:
        return f"unknown from_agent '{from_agent}'"
    if item_type not in ALLOWED_OUTBOX_TYPES:
        return f"unknown type '{item_type}'"
    if not title or len(title) > 160:
        return "title must be 1..160 chars"
    if len(inp) > 2000:
        return "input exceeds 2000 chars"
    return None


def is_duplicate_outbox(
    item: dict,
    seen_items: list[dict],
    now: Optional[datetime] = None,
    window_days: int = DEDUPE_WINDOW_DAYS,
) -> tuple[bool, str]:
    """Double-checked dedupe ported from pRAshAgents hub/lib/dedupe.mjs."""
    cutoff = _now_utc(now) - timedelta(days=window_days)
    key = canonical_request_key(item)
    urls = _extract_urls(str(item.get("input") or ""))
    tokens = _topic_tokens(str(item.get("title") or ""))
    to_agent = str(item.get("to_agent") or "").strip().lower()
    item_type = str(item.get("type") or "proposal").strip().lower()

    for prev in seen_items:
        prev_ts = _parse_iso(str(prev.get("created_at") or ""))
        if prev_ts and prev_ts < cutoff:
            continue
        if str(prev.get("to_agent") or "").lower() != to_agent:
            continue
        if str(prev.get("type") or "proposal").lower() != item_type:
            continue
        if canonical_request_key(prev) == key:
            return True, f"exact key match ({key})"
        prev_urls = _extract_urls(str(prev.get("input") or ""))
        if urls and prev_urls and urls.issubset(prev_urls) and not item.get("dedupe_key"):
            return True, "all URLs already covered"
        if item_type != "audit" and not item.get("dedupe_key"):
            prev_tokens = _topic_tokens(str(prev.get("title") or ""))
            shared = tokens & prev_tokens
            union = tokens | prev_tokens
            if union and len(shared) >= 2 and (len(shared) / len(union)) >= 0.75:
                return True, f"title Jaccard >= 0.75 ({len(shared)}/{len(union)})"
    return False, ""


def _load_outbox_seen(swarm_dir: Path) -> list[dict]:
    path = swarm_dir / "state" / "outbox_seen.jsonl"
    if not path.exists():
        return []
    out: list[dict] = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        try:
            obj = json.loads(ln)
            if isinstance(obj, dict):
                out.append(obj)
        except json.JSONDecodeError:
            continue
    return out


def _save_outbox_seen(swarm_dir: Path, seen: list[dict]) -> None:
    path = swarm_dir / "state" / "outbox_seen.jsonl"
    trimmed = seen[-200:]
    _write_atomic(path, "\n".join(json.dumps(x, ensure_ascii=False) for x in trimmed) + ("\n" if trimmed else ""))


def enqueue_outbox_item(swarm_dir: Path, item: dict, now: Optional[datetime] = None) -> tuple[bool, str]:
    """Validate and enqueue one outbox JSON handoff (first dedupe pass)."""
    err = _validate_outbox_item(item)
    if err:
        return False, f"invalid: {err}"
    ts = _now_utc(now).isoformat()
    enriched = {
        "from_agent": str(item.get("from_agent") or "council").lower(),
        "to_agent": str(item["to_agent"]).lower(),
        "type": str(item.get("type") or "proposal").lower(),
        "title": str(item["title"]).strip(),
        "input": str(item.get("input") or "").strip(),
        "why": str(item.get("why") or "").strip()[:400],
        "dedupe_key": str(item.get("dedupe_key") or "").strip(),
        "created_at": str(item.get("created_at") or ts),
    }
    seen = _load_outbox_seen(swarm_dir)
    is_dup, reason = is_duplicate_outbox(enriched, seen, now=now)
    if is_dup:
        return False, f"duplicate: {reason}"
    outbox_dir = swarm_dir / "outbox"
    outbox_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", enriched["title"].lower()).strip("-")[:40] or "item"
    digest = hashlib.sha256(json.dumps(enriched, sort_keys=True).encode("utf-8")).hexdigest()[:8]
    dest = outbox_dir / f"{_now_utc(now).strftime('%Y%m%d')}-{enriched['to_agent']}-{slug}-{digest}.json"
    _write_atomic(dest, json.dumps(enriched, indent=2, ensure_ascii=False) + "\n")
    return True, dest.name


def process_outbox(swarm_dir: Path, now: Optional[datetime] = None) -> dict:
    """Validate, re-dedupe (`for_run`), and move pending outbox/*.json to processed/."""
    outbox_dir = swarm_dir / "outbox"
    processed_dir = outbox_dir / "processed"
    if not outbox_dir.exists():
        return {"processed": 0, "rejected": 0, "duplicates": [], "accepted": [], "pending": 0}
    files = sorted(f for f in outbox_dir.iterdir() if f.is_file() and f.suffix == ".json")
    seen = _load_outbox_seen(swarm_dir)
    accepted: list[dict] = []
    duplicates: list[str] = []
    rejected = 0
    processed_dir.mkdir(parents=True, exist_ok=True)
    stamp = _now_utc(now).strftime("%Y%m%dT%H%M%SZ")

    for f in files[:MAX_OUTBOX_PER_RUN]:
        try:
            item = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            rejected += 1
            f.replace(processed_dir / f"{stamp}-invalid-{f.name}")
            continue
        err = _validate_outbox_item(item)
        if err:
            rejected += 1
            f.replace(processed_dir / f"{stamp}-invalid-{f.name}")
            continue
        is_dup, reason = is_duplicate_outbox(item, seen, now=now)
        if is_dup:
            rejected += 1
            duplicates.append(f"{item.get('title', f.name)}: {reason}")
            f.replace(processed_dir / f"{stamp}-dup-{f.name}")
            continue
        accepted.append(item)
        seen.append(item)
        f.replace(processed_dir / f"{stamp}-{f.name}")

    _save_outbox_seen(swarm_dir, seen)
    # Bound processed archive by filename (safe across fresh git checkouts).
    old_processed = sorted((p for p in processed_dir.iterdir() if p.is_file()), key=lambda p: p.name, reverse=True)
    for p in old_processed[MAX_OUTBOX_PROCESSED_KEEP:]:
        p.unlink(missing_ok=True)

    remaining = max(0, len(files) - MAX_OUTBOX_PER_RUN)
    return {
        "processed": len(accepted),
        "rejected": rejected,
        "duplicates": duplicates,
        "accepted": accepted,
        "pending": remaining,
    }


# ── 4. Run History, Evolve Clock & Snapshots ────────────────────────────

def load_run_history(swarm_dir: Path) -> list[dict]:
    path = swarm_dir / "state" / "runs.jsonl"
    if not path.exists():
        return []
    out: list[dict] = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        try:
            obj = json.loads(ln)
            if isinstance(obj, dict):
                out.append(obj)
        except json.JSONDecodeError:
            continue
    return out


def append_run_record(swarm_dir: Path, record: dict) -> list[dict]:
    history = load_run_history(swarm_dir)
    history.append(record)
    history = history[-MAX_RUN_HISTORY:]
    path = swarm_dir / "state" / "runs.jsonl"
    _write_atomic(path, "\n".join(json.dumps(r, ensure_ascii=False) for r in history) + "\n")
    return history


def _newest_learning_ts(swarm_dir: Path) -> Optional[datetime]:
    candidates: list[float] = []
    lessons = swarm_dir / "lessons.md"
    if lessons.exists():
        candidates.append(lessons.stat().st_mtime)
    skills_dir = swarm_dir / "skills"
    if skills_dir.exists():
        for p in skills_dir.glob("*/SKILL.md"):
            candidates.append(p.stat().st_mtime)
    if not candidates:
        return None
    return datetime.fromtimestamp(max(candidates), tz=timezone.utc)


def evolve_state(swarm_dir: Path, now: Optional[datetime] = None, cfg: Optional[dict] = None) -> dict:
    """Single-clock auto-evolve check modeled on pRAshAgents EVOLVE_DEFAULTS."""
    settings = {**EVOLVE_DEFAULTS, **(cfg or {})}
    current = _now_utc(now)
    history = load_run_history(swarm_dir)
    last_evolve_idx = -1
    last_evolve_ts: Optional[datetime] = None
    for i, rec in enumerate(history):
        if rec.get("evolve_ran"):
            last_evolve_idx = i
            last_evolve_ts = _parse_iso(str(rec.get("ts") or ""))

    runs_since = len(history) - last_evolve_idx - 1
    hours_since = (current - last_evolve_ts).total_seconds() / 3600.0 if last_evolve_ts else float("inf")
    days_since = hours_since / 24.0
    newest_learning = _newest_learning_ts(swarm_dir)
    changed_since = bool(newest_learning and (last_evolve_ts is None or newest_learning > last_evolve_ts))

    if hours_since < settings["min_hours"]:
        return {
            "due": False,
            "reason": f"cooldown ({hours_since:.1f}h < {settings['min_hours']}h)",
            "runs_since": runs_since,
            "last_evolve": last_evolve_ts.isoformat() if last_evolve_ts else None,
        }
    if runs_since >= settings["after_tasks"]:
        return {
            "due": True,
            "reason": f"activity threshold ({runs_since} runs >= {settings['after_tasks']})",
            "runs_since": runs_since,
            "last_evolve": last_evolve_ts.isoformat() if last_evolve_ts else None,
        }
    if last_evolve_ts is None and (runs_since > 0 or changed_since):
        return {
            "due": True,
            "reason": "initial baseline evolve",
            "runs_since": runs_since,
            "last_evolve": None,
        }
    if days_since >= settings["max_days"] and (runs_since > 0 or changed_since):
        return {
            "due": True,
            "reason": f"periodic schedule ({days_since:.1f}d >= {settings['max_days']}d)",
            "runs_since": runs_since,
            "last_evolve": last_evolve_ts.isoformat() if last_evolve_ts else None,
        }
    return {
        "due": False,
        "reason": "idle (no new runs or learnings)",
        "runs_since": runs_since,
        "last_evolve": last_evolve_ts.isoformat() if last_evolve_ts else None,
    }


def _recurring_lesson_keys(history: list[dict], window_days: int = 14, now: Optional[datetime] = None) -> list[tuple[str, int]]:
    cutoff = _now_utc(now) - timedelta(days=window_days)
    counts: Counter[str] = Counter()
    for rec in history:
        ts = _parse_iso(str(rec.get("ts") or ""))
        if ts and ts < cutoff:
            continue
        for key in rec.get("lesson_keys") or []:
            counts[str(key)] += 1
    return [(k, c) for k, c in counts.most_common() if c >= 2]


def run_auto_evolve(
    swarm_dir: Path,
    compact_fn: Callable[[], dict],
    lesson_rows: Optional[list[dict]] = None,
    now: Optional[datetime] = None,
    cfg: Optional[dict] = None,
    force: bool = False,
) -> dict:
    """Execute bounded self-evolution: compact memory, promote recurring lessons, validate skills."""
    state = evolve_state(swarm_dir, now=now, cfg=cfg)
    if not force and not state["due"]:
        return {"ran": False, "reason": state["reason"], "skills_changed": [], "validation_errors": []}

    reason = "forced" if force else state["reason"]
    mem_result = compact_fn() or {}
    history = load_run_history(swarm_dir)
    recurring = _recurring_lesson_keys(history, window_days=14, now=now)
    skills_changed: list[str] = []
    rolled_back: list[str] = []

    lesson_map = {row.get("key"): row.get("text", "") for row in (lesson_rows or [])}
    date_str = _now_utc(now).strftime("%Y-%m-%d")

    # Promote repeated lesson keys (>= 2x in 14d) into ground-truth-audit skill pitfalls.
    target_skill = swarm_dir / "skills" / "ground-truth-audit" / "SKILL.md"
    if recurring and target_skill.exists():
        original = target_skill.read_text(encoding="utf-8")
        additions = []
        for key, count in recurring[:3]:
            marker = f"[{key}]"
            if marker in original:
                continue
            text = lesson_map.get(key) or f"Recurring issue observed {count}x in the last 14 days."
            additions.append(f"- **Promoted ({date_str}, {count}x) {marker}**: {text[:180]}")
        if additions:
            if "Last updated:" in original:
                head, tail = original.split("Last updated:", 1)
                tail_rest = tail.split("\n", 1)[1] if "\n" in tail else ""
                updated = (
                    head.rstrip() + "\n" + "\n".join(additions)
                    + f"\n\nLast updated: {date_str}: promoted recurring lesson(s) {', '.join(k for k, _ in recurring[:3])}.\n"
                    + tail_rest
                ).strip() + "\n"
            else:
                updated = original.rstrip() + "\n" + "\n".join(additions) + "\n"
            _write_atomic(target_skill, updated)
            errors = validate_skills(swarm_dir)
            if errors:
                # Automatic rollback on any failed validation gate.
                _write_atomic(target_skill, original)
                rolled_back.extend(errors)
            else:
                skills_changed.append("ground-truth-audit")
                append_skill_changelog(
                    swarm_dir,
                    f"Updated `ground-truth-audit`: promoted {len(additions)} recurring lesson(s) "
                    f"({', '.join(k for k, _ in recurring[:3])}).",
                    now=now,
                )

    return {
        "ran": True,
        "reason": reason,
        "memory_compacted": bool(mem_result.get("compacted")),
        "archived_bullets": int(mem_result.get("archived_count", 0)),
        "skills_changed": skills_changed,
        "validation_errors": rolled_back,
        "recurring_lessons": recurring,
    }


def build_snapshots(
    swarm_dir: Path,
    results: Optional[dict] = None,
    model_health: Optional[dict] = None,
    memory_stats: Optional[dict] = None,
    outbox_stats: Optional[dict] = None,
    evolve_info: Optional[dict] = None,
    overall_fitness: Optional[float] = None,
    now: Optional[datetime] = None,
) -> dict:
    """Write read-only state/feedback.md and state/team-status.md digests."""
    ts = _now_utc(now)
    date_str = ts.strftime("%Y-%m-%d")
    cutoff = ts - timedelta(days=14)
    history = load_run_history(swarm_dir)
    recent = [r for r in history if (_parse_iso(str(r.get("ts") or "")) or ts) >= cutoff]

    warn_runs = sum(1 for r in recent if r.get("warnings"))
    scout_blocks = sum(1 for r in recent if r.get("scout_published") is False)
    dedupe_rej = sum(int(r.get("dedupe_rejected") or 0) for r in recent)
    total_archived = sum(int(r.get("archived_bullets") or 0) for r in recent)
    recurring = _recurring_lesson_keys(history, window_days=14, now=ts)
    last_evolve = next((r.get("date") for r in reversed(history) if r.get("evolve_ran")), "never")

    mem = memory_stats or {}
    mem_words = int(mem.get("word_count") or 0)
    headroom = round(max(0.0, (MAX_MEMORY_WORDS - mem_words) / MAX_MEMORY_WORDS * 100.0), 1)
    missing_models = (model_health or {}).get("missing") or []
    skills = load_skills_index(swarm_dir)
    skill_errors = validate_skills(swarm_dir)

    fb_lines = [
        "# AI Eco Feedback Snapshot (14-Day Telemetry)",
        f"*Generated: {date_str} | Read-only digest from `state/runs.jsonl`*",
        "",
        f"- **Recent runs (14d)**: {len(recent)} ({warn_runs} with warnings, {scout_blocks} Scout blog blocks)",
        f"- **Memory status**: {mem_words} / {MAX_MEMORY_WORDS} words ({headroom}% headroom), {total_archived} bullets archived in 14d",
        f"- **Over permanent budget**: {'yes — trim non-dated sections' if mem.get('over_budget_permanent') else 'no'}",
        f"- **Outbox duplicate rejections (14d)**: {dedupe_rej}",
        f"- **Missing/unlisted models**: {', '.join(missing_models) if missing_models else 'none'}",
        f"- **Skills validated**: {len(skills)} skill(s), {len(skill_errors)} validation error(s)",
        f"- **Last auto-evolve**: {last_evolve}",
        "",
        "## Promotion Candidates (Lessons Seen >= 2x in 14d)",
    ]
    if recurring:
        for key, count in recurring:
            fb_lines.append(f"- `{key}` ({count}x) — promote to `ecosystem_swarm/skills/`")
    else:
        fb_lines.append("- None right now.")
    if skill_errors:
        fb_lines.append("\n## Skill Validation Errors")
        for err in skill_errors:
            fb_lines.append(f"- {err}")

    feedback_path = swarm_dir / "state" / "feedback.md"
    _write_atomic(feedback_path, "\n".join(fb_lines) + "\n")

    ob = outbox_stats or {}
    ev = evolve_info or {}
    res = results or {}
    status_lines = [
        "# AI Eco Team Status Snapshot",
        f"*Generated: {date_str} | Overall fitness: {overall_fitness if overall_fitness is not None else 'n/a'}%*",
        "",
        f"- **Skills library**: {', '.join(sk['slug'] for sk in skills) or 'none'} ({len(skills)} total)",
        f"- **Memory**: {mem_words} / {MAX_MEMORY_WORDS} words ({headroom}% headroom)",
        f"- **Outbox**: {ob.get('processed', 0)} accepted, {ob.get('rejected', 0)} rejected, {ob.get('pending', 0)} pending",
        f"- **Auto-evolve**: {'ran (' + str(ev.get('reason', '')) + ')' if ev.get('ran') else 'skipped (' + str(ev.get('reason', 'n/a')) + ')'}",
        f"- **Agent warnings this run**: {', '.join(k for k, v in res.items() if isinstance(v, dict) and v.get('ok') is False) or 'none'}",
        f"- **Actual models recorded**: {', '.join(recent[-1].get('actual_models') or []) if recent and recent[-1].get('actual_models') else 'not logged / template fallback'}",
    ]
    team_status_path = swarm_dir / "state" / "team-status.md"
    _write_atomic(team_status_path, "\n".join(status_lines) + "\n")

    return {"feedback_path": str(feedback_path), "team_status_path": str(team_status_path), "skill_errors": skill_errors}
