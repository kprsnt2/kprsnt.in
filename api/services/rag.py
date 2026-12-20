"""
RAG Chat service: corpus building, retrieval and context formatting.

Retrieval works with no API key at all. Every chunk of the portfolio
knowledge base (plus blog summaries) is indexed with BM25 when the process
starts, so the chat can always find the passages that match a question.

If ``chat_data/embeddings.json`` exists *and* a query embedding can be made
(OpenAI or NVIDIA key present), the dense ranking is fused with the BM25
ranking by reciprocal rank fusion. Without either, BM25 alone is used, which
is what production runs today (it only has a Gemini key).

``tests/evals/rag_golden.json`` holds questions with the chunk ids that
should answer them; ``tests/test_rag_eval.py`` and ``scripts/eval_rag.py``
score retrieval against it, so a change that makes the bot worse at finding
the right facts fails CI.
"""
import json
import logging
import math
import os
import re
from collections import Counter

_BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

# Cache embeddings in memory (loaded once per cold start). A missing file is
# cached with a sentinel so we don't re-probe the disk on every request.
_embeddings_cache = None
_EMBEDDINGS_MISSING = object()

_lexical_index = None


# ── Corpus ───────────────────────────────────────────────────────────────

def _blog_chunks():
    """Blog summaries from blog_data/*.json (title, excerpt, tags, insights)."""
    chunks = []
    blog_dir = os.path.join(_BASE_DIR, 'blog_data')
    if not os.path.isdir(blog_dir):
        return chunks
    for name in sorted(os.listdir(blog_dir)):
        if not name.endswith('.json') or name == 'sample.json':
            continue
        try:
            with open(os.path.join(blog_dir, name), 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            continue
        if not isinstance(data, dict) or not data.get('title') or not data.get('excerpt'):
            continue
        text = f"Blog Post: {data['title']}\n{data.get('excerpt', '')}"
        tags = data.get('tags')
        if isinstance(tags, list) and tags:
            text += f"\nTags: {', '.join(str(t) for t in tags)}"
        if data.get('insights'):
            text += f"\nInsights: {data['insights']}"
        slug = data.get('slug') or name[:-5]
        text += f"\nURL: https://kprsnt.in/blog/{slug}"
        chunks.append({
            'id': f"blog-{slug}",
            'type': 'blog',
            'title': data['title'],
            'text': text[:1200],
        })
    return chunks


def build_corpus():
    """All retrievable chunks: portfolio knowledge base + blog summaries.

    Shared by the runtime index and scripts/build_embeddings.py so the dense
    and lexical indexes always cover the same chunk ids.
    """
    try:
        from data.portfolio_kb import get_embedding_chunks
    except ImportError:
        from api.data.portfolio_kb import get_embedding_chunks
    chunks = list(get_embedding_chunks())
    chunks.extend(_blog_chunks())
    return chunks


# ── Lexical (BM25) retrieval: no network, no key ────────────────────────

_STOPWORDS = frozenset("""
a an and are as at be been but by can could did do does for from had has have he her his how i if in
into is it its me my of on or our she so than that the their them then there these they this to
was we were what when where which who whom why will with would you your about tell any
prashanth prashanth's kprsnt him
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.\-]*")

# Visitors ask in their own words; the knowledge base uses the portfolio's.
# Each query term on the left also searches for the terms on the right.
_QUERY_EXPANSIONS = {
    'website': ['site', 'portfolio'],
    'host': ['cloud', 'run', 'deploy', 'docker'],
    'based': ['location', 'hyderabad'],
    'live': ['location', 'hyderabad'],
    'provider': ['platform', 'model'],
    'mcp': ['fastmcp', 'protocol'],
    'job': ['experience'],
    'work': ['experience'],
    'study': ['education'],
    'degree': ['education'],
    'college': ['education'],
    'contact': ['email', 'interview'],
    'hire': ['interview', 'target', 'role'],
    'compaction': ['memory', 'retention', 'archive', 'bullets'],
    'compact': ['memory', 'compaction', 'retention'],
    'retention': ['memory', 'compaction', 'keep', 'rules'],
    'persistent': ['memory', 'living', 'compaction'],
}


def _stem(tok):
    """Very small suffix stripper so 'hosted', 'hosting', 'providers' match their roots."""
    if len(tok) <= 4 or not tok.isalpha():
        return tok
    for suffix, repl in (('ies', 'y'), ('ing', ''), ('ed', ''), ('s', '')):
        if tok.endswith(suffix) and not tok.endswith('ss') and len(tok) - len(suffix) >= 3:
            return tok[: -len(suffix)] + repl
    return tok


_EXPANSIONS_BY_STEM = {_stem(k): v for k, v in _QUERY_EXPANSIONS.items()}


def tokenize(text):
    """Lowercase, stemmed word tokens without stopwords; keeps tokens like gpt-oss-20b, c++, node.js."""
    out = []
    for tok in _TOKEN_RE.findall((text or '').lower()):
        tok = tok.strip('.-')
        if not tok or tok in _STOPWORDS:
            continue
        out.append(_stem(tok))
        # Also index the parts of hyphenated/dotted words ("gpt-oss-20b" -> gpt, oss, 20b).
        if '-' in tok or '.' in tok:
            out.extend(_stem(p) for p in re.split(r"[-.]", tok) if p and p not in _STOPWORDS)
    return out


def expand_query(tokens):
    """Add the expansion terms for each query token (expansions are not stemmed twice)."""
    out = list(tokens)
    for t in tokens:
        out.extend(_stem(x) for x in _EXPANSIONS_BY_STEM.get(t, ()))
    return out


class BM25Index:
    """Okapi BM25 over chunk title + text. Title terms are counted twice."""

    def __init__(self, chunks, k1=1.4, b=0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.doc_tf = []
        self.doc_len = []
        df = Counter()
        for c in chunks:
            toks = tokenize(c.get('title', '')) * 2 + tokenize(c.get('text', ''))
            tf = Counter(toks)
            self.doc_tf.append(tf)
            self.doc_len.append(len(toks))
            df.update(tf.keys())
        n = max(len(chunks), 1)
        self.avgdl = (sum(self.doc_len) / n) if self.doc_len else 0.0
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def search(self, query, top_k=5):
        q = expand_query(tokenize(query))
        if not q or not self.chunks:
            return []
        scored = []
        for i, tf in enumerate(self.doc_tf):
            score = 0.0
            dl = self.doc_len[i] or 1
            for t in q:
                f = tf.get(t)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
                score += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
            if score > 0:
                scored.append((score, i))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [(s, self.chunks[i]) for s, i in scored[:top_k]]


def get_lexical_index():
    """Build the BM25 index once per process (~50 chunks, a few milliseconds)."""
    global _lexical_index
    if _lexical_index is None:
        try:
            _lexical_index = BM25Index(build_corpus())
        except Exception as e:
            logging.error(f"Failed to build lexical index: {e}")
            _lexical_index = BM25Index([])
    return _lexical_index


# ── Dense retrieval (optional) ──────────────────────────────────────────

def _load_embeddings():
    """Load pre-computed embeddings from chat_data/embeddings.json."""
    global _embeddings_cache
    if _embeddings_cache is not None:
        return None if _embeddings_cache is _EMBEDDINGS_MISSING else _embeddings_cache

    embeddings_path = os.path.join(_BASE_DIR, 'chat_data', 'embeddings.json')
    if not os.path.exists(embeddings_path):
        logging.info("Embeddings file not found; chat uses BM25 retrieval only")
        _embeddings_cache = _EMBEDDINGS_MISSING
        return None

    try:
        with open(embeddings_path, 'r', encoding='utf-8') as f:
            _embeddings_cache = json.load(f)
        logging.info(f"Loaded {_embeddings_cache.get('total_chunks', 0)} embedding chunks")
        return _embeddings_cache
    except Exception as e:
        logging.error(f"Failed to load embeddings: {e}")
        _embeddings_cache = _EMBEDDINGS_MISSING
        return None


def cosine_similarity(a, b):
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0
    return dot / (norm_a * norm_b)


def retrieve_chunks(query_embedding, embeddings_data, top_k=5):
    """Retrieve top-k most similar chunks by cosine similarity."""
    if not query_embedding or not embeddings_data:
        return []
    chunks = embeddings_data.get("chunks", [])
    scored = []
    for chunk in chunks:
        sim = cosine_similarity(query_embedding, chunk["embedding"])
        scored.append((sim, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [(score, {k: v for k, v in c.items() if k != "embedding"})
            for score, c in scored[:top_k]]


# ── Hybrid retrieval ────────────────────────────────────────────────────

def reciprocal_rank_fusion(rankings, top_k=5, k=60):
    """Fuse several ranked lists of (score, chunk) by chunk id."""
    fused = {}
    by_id = {}
    for ranking in rankings:
        for rank, (_score, chunk) in enumerate(ranking):
            cid = chunk.get('id')
            by_id.setdefault(cid, chunk)
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + rank + 1)
    order = sorted(fused.items(), key=lambda x: x[1], reverse=True)[:top_k]
    return [(score, by_id[cid]) for cid, score in order]


def retrieve(query, top_k=5, embed_fn=None):
    """Best available retrieval for a question.

    Returns ``(results, mode)`` where results is a list of (score, chunk)
    and mode is ``"hybrid"``, ``"dense"``, ``"bm25"`` or ``"none"``.
    ``embed_fn`` turns text into a vector (``ai_config.get_embedding``); it is
    only called when an embeddings file exists, so production makes no
    embedding request today.
    """
    lexical = get_lexical_index().search(query, top_k=max(top_k * 2, 10))
    dense = []
    embeddings_data = _load_embeddings()
    if embeddings_data and embed_fn is not None:
        try:
            q_emb = embed_fn(query)
        except Exception as e:
            logging.warning(f"Query embedding failed: {e}")
            q_emb = None
        if q_emb:
            dense = retrieve_chunks(q_emb, embeddings_data, top_k=max(top_k * 2, 10))
    if dense and lexical:
        return reciprocal_rank_fusion([dense, lexical], top_k=top_k), 'hybrid'
    if dense:
        return dense[:top_k], 'dense'
    if lexical:
        return lexical[:top_k], 'bm25'
    return [], 'none'


def format_context(results):
    """Render retrieved chunks for a prompt."""
    return "\n\n".join(
        f"[{c.get('type', 'info').upper()}: {c.get('title', '')}]\n{c.get('text', '')}"
        for _score, c in results
    )
