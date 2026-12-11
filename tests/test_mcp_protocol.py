"""Tests for the MCP protocol upgrade and the contact (write) tool."""
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import api.ai_eco_mcp as eco  # noqa: E402
import api.mseat_mcp as mseat  # noqa: E402
import api.services.contact as contact  # noqa: E402
from api.mcp_protocol import (  # noqa: E402
    LATEST_PROTOCOL_VERSION, SUPPORTED_PROTOCOL_VERSIONS, negotiate_protocol_version, tool_result,
)

ORIGIN = {"Origin": "https://kprsnt.in"}


@pytest.fixture
def client():
    from api.index import app
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture(autouse=True)
def fresh_limits(monkeypatch):
    import api.index as idx
    from api.services.security import RateLimiter
    monkeypatch.setattr(idx, "_mcp_write_limiter", RateLimiter(3600, 3))
    monkeypatch.setattr(idx, "_mcp_limiter", RateLimiter(60, 1000))
    monkeypatch.setattr(contact, "_day", {"date": None, "count": 0})


def _init(mod, version):
    params = {"protocolVersion": version} if version else {}
    return mod.process_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params})


# ── Version negotiation ────────────────────────────────────────────────

@pytest.mark.parametrize("mod", [eco, mseat])
def test_initialize_echoes_a_supported_version(mod):
    for v in SUPPORTED_PROTOCOL_VERSIONS:
        assert _init(mod, v)["result"]["protocolVersion"] == v


@pytest.mark.parametrize("mod", [eco, mseat])
def test_initialize_answers_latest_for_unknown_or_missing_version(mod):
    assert _init(mod, "1999-01-01")["result"]["protocolVersion"] == LATEST_PROTOCOL_VERSION
    assert _init(mod, None)["result"]["protocolVersion"] == LATEST_PROTOCOL_VERSION
    assert negotiate_protocol_version(123) == LATEST_PROTOCOL_VERSION


@pytest.mark.parametrize("mod", [eco, mseat])
def test_notifications_get_no_response(mod):
    assert mod.process_mcp_request({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


@pytest.mark.parametrize("mod", [eco, mseat])
def test_unknown_method_and_tool_error_codes(mod):
    r = mod.process_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "nope/never"})
    assert r["error"]["code"] == -32601
    r = mod.process_mcp_request({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}})
    assert r["error"]["code"] == -32602


# ── Tool metadata and structured output ────────────────────────────────

@pytest.mark.parametrize("mod", [eco, mseat])
def test_every_tool_has_title_and_annotations(mod):
    tools = mod.process_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    for t in tools:
        assert t["title"] and isinstance(t["annotations"], dict), t["name"]
        assert "readOnlyHint" in t["annotations"]


def test_only_the_contact_tool_writes():
    writers = [t["name"] for t in eco.MCP_TOOLS if not t["annotations"]["readOnlyHint"]]
    assert writers == ["send_message_to_prashanth"]
    assert all(t["annotations"]["readOnlyHint"] for t in mseat.MCP_TOOLS)


def test_tool_results_carry_structured_content():
    r = eco.process_mcp_request({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                                 "params": {"name": "get_site_overview", "arguments": {}}})["result"]
    assert r["isError"] is False
    assert isinstance(r["structuredContent"], dict)
    assert r["content"][0]["type"] == "text"
    assert "structuredContent" not in tool_result("plain text")


# ── Contact tool ───────────────────────────────────────────────────────

GOOD = {"name": "Jane Recruiter", "email": "jane@example.com", "company": "Acme",
        "topic": "hiring", "message": "We have an AI engineer role you might like. Can we talk?"}


def _call(args, name="send_message_to_prashanth"):
    return eco.process_mcp_request({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                                    "params": {"name": name, "arguments": args}})["result"]


def test_contact_validation():
    assert contact.validate_contact(GOOD)[1] is None
    bad = [
        {**GOOD, "email": "not-an-email"},
        {**GOOD, "email": "a@b.c\r\nBcc: x@y.z"},
        {**GOOD, "name": ""},
        {**GOOD, "topic": "sales-spam"},
        {**GOOD, "message": "hi"},
        {**GOOD, "message": "x" * 3001},
        "not a dict",
    ]
    for args in bad:
        assert contact.validate_contact(args)[1], args
    clean, _ = contact.validate_contact({**GOOD, "name": "Jane\r\nBcc: evil@x.y"})
    assert "\n" not in clean["name"] and "\r" not in clean["name"]


def test_contact_tool_sends_and_reports(monkeypatch):
    sent = []
    import api.services.notify as notify
    monkeypatch.setattr(notify, "notify_contact_request", lambda c: sent.append(c) or True)
    r = _call(GOOD)
    assert r["isError"] is False and r["structuredContent"]["sent"] is True
    assert sent[0]["email"] == "jane@example.com" and sent[0]["topic"] == "hiring"


def test_contact_tool_reports_failure_and_frees_the_slot(monkeypatch):
    import api.services.notify as notify
    monkeypatch.setattr(notify, "notify_contact_request", lambda c: False)
    r = _call(GOOD)
    assert r["isError"] is True and r["structuredContent"]["sent"] is False
    assert contact._day["count"] == 0


def test_contact_tool_rejects_bad_input_without_sending(monkeypatch):
    import api.services.notify as notify
    monkeypatch.setattr(notify, "notify_contact_request", lambda c: pytest.fail("must not send"))
    r = _call({**GOOD, "email": "nope"})
    assert r["isError"] is True and "email" in r["structuredContent"]["error"]


def test_daily_cap(monkeypatch):
    monkeypatch.setattr(contact, "DAILY_CAP", 2)
    d = date(2026, 12, 11)
    assert contact.take_daily_slot(d) and contact.take_daily_slot(d)
    assert not contact.take_daily_slot(d)
    assert contact.take_daily_slot(date(2026, 12, 12))  # resets the next day


def test_notify_contact_payload(monkeypatch):
    import api.services.notify as notify
    captured = {}

    class R:
        status_code = 200

    def fake_post(url, json=None, headers=None, timeout=None):
        captured.update(url=url, json=json, headers=headers)
        return R()

    monkeypatch.setenv("CHAT_NOTIFY_URL", "https://worker.example/notify")
    monkeypatch.setenv("CHAT_NOTIFY_SECRET", "s3cret")
    monkeypatch.setattr(notify.httpx, "post", fake_post)
    clean, _ = contact.validate_contact(GOOD)
    assert notify.notify_contact_request(clean) is True
    assert captured["json"]["kind"] == "contact"
    assert captured["json"]["contact"]["email"] == "jane@example.com"
    assert "Acme" in captured["json"]["message"]
    assert captured["headers"]["X-Notify-Secret"] == "s3cret"

    monkeypatch.delenv("CHAT_NOTIFY_URL")
    assert notify.notify_contact_request(clean) is False


# ── HTTP route ─────────────────────────────────────────────────────────

def test_route_rejects_unknown_protocol_header(client):
    r = client.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                    headers={**ORIGIN, "MCP-Protocol-Version": "1999-01-01"})
    assert r.status_code == 400
    r = client.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                    headers={**ORIGIN, "MCP-Protocol-Version": LATEST_PROTOCOL_VERSION})
    assert r.status_code == 200


def test_route_notification_is_202(client):
    r = client.post("/api/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=ORIGIN)
    assert r.status_code == 202 and r.data == b""


def test_route_get_stream_probe_from_new_client_is_405_old_sse_still_works(client):
    r = client.get("/api/mcp", headers={"Accept": "text/event-stream", "MCP-Protocol-Version": LATEST_PROTOCOL_VERSION})
    assert r.status_code == 405
    r = client.get("/api/mcp/sse", headers={"Accept": "text/event-stream"})
    assert r.status_code == 200 and r.mimetype == "text/event-stream"


def test_route_preflight_allows_protocol_header(client):
    r = client.options("/api/mcp")
    assert "mcp-protocol-version" in r.headers["Access-Control-Allow-Headers"].lower()


def test_route_limits_the_write_tool_per_caller(client, monkeypatch):
    import api.services.notify as notify
    sent = []
    monkeypatch.setattr(notify, "notify_contact_request", lambda c: sent.append(c) or True)
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "send_message_to_prashanth", "arguments": GOOD}}
    results = [client.post("/api/mcp", json=body, headers=ORIGIN).get_json()["result"] for _ in range(4)]
    assert [r["isError"] for r in results] == [False, False, False, True]
    assert len(sent) == 3
    # Read-only tools are not affected by the write quota.
    r = client.post("/api/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                      "params": {"name": "get_site_overview"}}, headers=ORIGIN)
    assert r.get_json()["result"]["isError"] is False
