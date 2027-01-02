"""Shared Model Context Protocol helpers for the site's MCP servers.

Both servers (``api/ai_eco_mcp.py`` and ``api/mseat_mcp.py``) are hand-written
JSON-RPC 2.0 handlers, so protocol details live here once:

* version negotiation: answer ``initialize`` with the version the client asked
  for when we support it, otherwise with our newest one (the spec's rule), so
  old clients keep working and new ones get the newer features;
* tool metadata from newer spec versions: ``title`` and behaviour
  ``annotations`` (read-only, destructive, idempotent, open-world);
* tool results that carry ``structuredContent`` next to the text block, so
  clients that read structured output don't have to parse JSON text.

No imports from the rest of the app: this module must load in the web app,
the stdio MCP mode and the tests alike.
"""
import json
from typing import Any, Dict, Iterable, List, Optional

# Newest first. Every version here uses the same JSON-RPC methods this server
# implements (initialize, ping, tools/*, resources/*, prompts/*).
SUPPORTED_PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
LATEST_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[0]

# Header that Streamable HTTP clients send on every request after initialize.
PROTOCOL_VERSION_HEADER = "MCP-Protocol-Version"

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


def negotiate_protocol_version(requested: Any) -> str:
    """The version to put in the initialize result."""
    if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS:
        return requested
    return LATEST_PROTOCOL_VERSION


def is_supported_protocol_version(value: Optional[str]) -> bool:
    """True when a client's MCP-Protocol-Version header is one we speak.
    A missing header is allowed: the spec says to assume 2025-03-26 then."""
    if value is None or value == "":
        return True
    return value.strip() in SUPPORTED_PROTOCOL_VERSIONS


def _title_from_name(name: str) -> str:
    return " ".join(w.capitalize() for w in str(name).replace("-", "_").split("_") if w)


def with_tool_metadata(tools: Iterable[Dict[str, Any]], annotations: Optional[Dict[str, Dict[str, Any]]] = None,
                       default: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Return copies of tool definitions with a ``title`` and ``annotations``.

    ``annotations`` maps a tool name to its own hints; every other tool gets
    ``default`` (read-only unless said otherwise). Existing values are kept.
    """
    annotations = annotations or {}
    default = READ_ONLY if default is None else default
    out = []
    for tool in tools:
        t = dict(tool)
        t.setdefault("title", _title_from_name(t.get("name", "")))
        hints = dict(annotations.get(t.get("name"), default))
        hints.setdefault("title", t["title"])
        t.setdefault("annotations", hints)
        out.append(t)
    return out


def tool_result(payload: Any, is_error: bool = False) -> Dict[str, Any]:
    """A tools/call result: a text block for every client, plus
    ``structuredContent`` when the payload is a JSON object."""
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=str)
    result: Dict[str, Any] = {"content": [{"type": "text", "text": text}], "isError": bool(is_error)}
    if isinstance(payload, dict):
        result["structuredContent"] = payload
    return result
