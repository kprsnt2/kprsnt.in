"""Contact requests that visitors' AI assistants send through the site's MCP server.

The ``send_message_to_prashanth`` tool is the server's only write tool: it
emails the owner (through the Cloudflare worker, see notify.py) and nothing
else. Everything a caller sends is checked here first, and the volume is
capped so a script can't flood the inbox:

* per caller: the web route limits this tool by client IP (api/index.py);
* per instance: at most ``DAILY_CAP`` requests a day are mailed.
"""
import re
import threading
from datetime import date

TOPICS = ("hiring", "freelance", "collaboration", "speaking", "feedback", "other")
DAILY_CAP = 40

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,190}\.[A-Za-z]{2,24}$")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_lock = threading.Lock()
_day = {"date": None, "count": 0}


def _one_line(value, limit):
    return re.sub(r"\s+", " ", _CONTROL_RE.sub("", str(value or ""))).strip()[:limit]


def validate_contact(args):
    """Return (contact, error). ``contact`` is a clean dict when error is None."""
    if not isinstance(args, dict):
        return None, "Arguments must be an object."
    name = _one_line(args.get("name"), 100)
    email = _one_line(args.get("email"), 254)
    company = _one_line(args.get("company"), 120)
    topic = _one_line(args.get("topic") or "other", 20).lower()
    message = _CONTROL_RE.sub("", str(args.get("message") or "")).strip()

    if len(name) < 2:
        return None, "Please give your name."
    if not _EMAIL_RE.match(email) or ".." in email:
        return None, "Please give a valid email address so Prashanth can reply."
    if topic not in TOPICS:
        return None, f"Topic must be one of: {', '.join(TOPICS)}."
    if len(message) < 20:
        return None, "Please write a message of at least 20 characters."
    if len(message) > 3000:
        return None, "Please keep the message under 3000 characters."
    return {"name": name, "email": email, "company": company, "topic": topic, "message": message}, None


def take_daily_slot(today=None):
    """Reserve one of today's slots. False once the day's cap is reached."""
    today = today or date.today()
    with _lock:
        if _day["date"] != today:
            _day["date"], _day["count"] = today, 0
        if _day["count"] >= DAILY_CAP:
            return False
        _day["count"] += 1
        return True


def release_daily_slot():
    """Give a slot back when the mail could not be delivered."""
    with _lock:
        if _day["count"] > 0:
            _day["count"] -= 1
