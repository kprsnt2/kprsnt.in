"""
Shared security helpers: client IP normalization, origin verification,
in-memory rate limiting, request-size checks and chat-history cleaning.

The rate limiter is intentionally dependency-free. On serverless (Vercel) each
warm instance keeps its own window, so this is best-effort abuse mitigation, not
a hard global quota. For global limits, swap in Vercel KV / Upstash.
"""
import hmac
import os
import time
import threading

# Cloud Run serves kprsnt.in through a domain mapping, so anyone can connect to
# Google's front end directly, skip Cloudflare, and send any CF-Connecting-IP
# or CF-Ray header they like. A Cloudflare Transform Rule adds this header,
# holding a shared secret, to every request it proxies (README → Deployment).
# With ORIGIN_VERIFY_SECRET set to the same value, only requests that carry it
# count as coming from Cloudflare. Unset, the check is off.
ORIGIN_VERIFY_HEADER = "X-Origin-Verify"

# Maximum accepted request body for public JSON-RPC endpoints (~1 MB).
MAX_MCP_BODY_BYTES = 1_048_576

# The chat endpoints (/api/chat, /api/chat_agent, /api/interview) take one
# question plus a few turns of history; a real request is a few KB.
MAX_CHAT_BODY_BYTES = 128 * 1024

# Client-supplied chat history that is passed on to the model.
CHAT_HISTORY_TURNS = 8        # the site's chat widget sends its last 8 turns
CHAT_TURN_CHARS = 4000        # the same cut the endpoints apply to the message
CHAT_HISTORY_CHARS = 12000    # all history turns together
_CHAT_ROLES = {"user": "user", "assistant": "assistant", "model": "assistant"}


def body_exceeds_limit(request, max_bytes: int = MAX_MCP_BODY_BYTES) -> bool:
    """Return True when the request body exceeds ``max_bytes``.

    Relies on Content-Length, which every HTTP client sets. Routes should
    reject before parsing to bound memory/CPU per request.
    """
    length = request.content_length
    return bool(length) and length > max_bytes


def _turn_text(item) -> str:
    content = item.get("content", item.get("parts"))
    if isinstance(content, list):
        # Text parts only ([{"text": ...}] or [{"type": "text", "text": ...}]).
        # Other parts, such as image_url, would make the provider fetch a URL.
        content = "\n".join(p["text"] for p in content
                            if isinstance(p, dict) and isinstance(p.get("text"), str))
    return content.strip() if isinstance(content, str) else ""


def clean_chat_history(history, current_message="") -> list:
    """Reduce client-supplied chat history to turns that are safe to send to the model.

    The history comes from the browser, so it is untrusted input:

    * only user and assistant turns are kept ("model" is Gemini's name for the
      assistant). A "system" turn sent by a client would otherwise reach the
      model with the same authority as the site's own system prompt;
    * only text is kept. List content is read by the model API as multimodal
      parts, for example an image URL that the provider then fetches;
    * the newest CHAT_HISTORY_TURNS turns are kept, each cut to CHAT_TURN_CHARS
      and all together to CHAT_HISTORY_CHARS, so one request cannot put a
      million characters into a paid model call;
    * a last user turn that repeats ``current_message`` is dropped. The site's
      chat widget sent each question both in ``history`` and as the message,
      so the model read every question twice.

    Returns a new list of ``{"role", "content"}`` dicts and never raises:
    malformed turns are dropped, not rejected.
    """
    if not isinstance(history, list):
        return []
    turns = []
    for item in history:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        role = _CHAT_ROLES.get(role) if isinstance(role, str) else None
        text = _turn_text(item)
        if role and text:
            turns.append({"role": role, "content": text[:CHAT_TURN_CHARS]})

    current = current_message.strip()[:CHAT_TURN_CHARS] if isinstance(current_message, str) else ""
    if current and turns and turns[-1] == {"role": "user", "content": current}:
        turns.pop()

    kept, budget = [], CHAT_HISTORY_CHARS
    for turn in reversed(turns[-CHAT_HISTORY_TURNS:]):
        budget -= len(turn["content"])
        if budget < 0:
            break          # older turns would not fit either: keep the newest run
        kept.append(turn)
    kept.reverse()
    return kept


def secret_equal(supplied, expected) -> bool:
    """Constant-time comparison of two secrets given as str.

    Compares UTF-8 bytes: secrets.compare_digest() raises TypeError for a str
    with non-ASCII characters, which a client can put in a header or a URL.
    An empty ``expected`` never matches.
    """
    if not expected:
        return False
    return hmac.compare_digest(str(supplied or "").encode("utf-8"), str(expected).encode("utf-8"))


def origin_verified(request):
    """Whether the request came through Cloudflare, as proven by the secret header.

    Returns None when ORIGIN_VERIFY_SECRET is not set (the check is off),
    otherwise True or False.
    """
    expected = os.environ.get("ORIGIN_VERIFY_SECRET", "").strip()
    if not expected:
        return None
    return secret_equal(request.headers.get(ORIGIN_VERIFY_HEADER, ""), expected)


def via_cloudflare(request) -> bool:
    """True if the request came through Cloudflare.

    With the check off, the CF-Ray header is all there is to go on, and a
    client can send that itself.
    """
    verified = origin_verified(request)
    if verified is None:
        return "CF-Ray" in request.headers
    return verified


def get_client_ip(request) -> str:
    """Return the best-guess client IP for rate-limit keying.

    Trusts platform-provided headers only, in order: ``CF-Connecting-IP``
    (Cloudflare overwrites this on every proxied request) and ``X-Real-IP``
    (set by other reverse proxies). Failing those, the LAST
    ``X-Forwarded-For`` hop, which is appended by the trusted proxy (Google's
    front end on Cloud Run). The first XFF hop is client-controlled and can be
    spoofed to rotate rate-limit keys, so it is never used. Falls back to
    remote_addr.

    With ORIGIN_VERIFY_SECRET set, CF-Connecting-IP counts only on requests
    that carry the secret, and X-Real-IP never does: nothing in front of
    Cloud Run sets it, so a client sending it directly could choose its own
    rate-limit key.
    """
    verified = origin_verified(request)
    if verified is None:
        trusted = ("CF-Connecting-IP", "X-Real-IP")
    else:
        trusted = ("CF-Connecting-IP",) if verified else ()
    for header in trusted:
        value = request.headers.get(header, "").strip()
        if value:
            return value
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        last = xff.split(",")[-1].strip()
        if last:
            return last
    return request.remote_addr or "unknown"


class RateLimiter:
    """Thread-safe sliding-window in-memory limiter with TTL pruning and a key cap.

    Allows up to ``max_requests`` hits per ``window_seconds`` (e.g.
    ``RateLimiter(60, 60)`` = 60 requests/minute), instead of enforcing a
    fixed minimum interval between requests. State lives in the process, so if
    you ever scale past one container instance each instance keeps its own
    window: this is best-effort abuse mitigation, not a hard global quota. For
    global limits, back it with the Upstash/KV store used by
    ``services.ailearn_sync``.
    """

    def __init__(self, window_seconds: float, max_requests: int = 60, max_keys: int = 10000):
        self.window = window_seconds
        self.max_requests = max_requests
        self.max_keys = max_keys
        self._hits = {}  # key -> list of hit timestamps within the window
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        self._hits = {k: [t for t in ts if t > now - self.window]
                      for k, ts in self._hits.items() if ts and max(ts) > now - self.window}
        # Hard cap: evict the oldest entries if still over budget.
        if len(self._hits) > self.max_keys:
            for key in sorted(self._hits, key=lambda k: max(self._hits[k]))[:len(self._hits) - self.max_keys]:
                self._hits.pop(key, None)

    def check(self, key: str):
        """Record a hit for ``key``.

        Returns ``(allowed, retry_after_seconds)``. When ``allowed`` is False the
        caller should respond 429 and may include ``retry_after_seconds``.
        """
        now = time.time()
        with self._lock:
            if len(self._hits) > self.max_keys:
                self._prune(now)
            hits = [t for t in self._hits.get(key, []) if t > now - self.window]
            if len(hits) >= self.max_requests:
                self._hits[key] = hits
                return False, max(0.0, hits[0] + self.window - now)
            hits.append(now)
            self._hits[key] = hits
            return True, 0.0
