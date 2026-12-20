"""Zero-dependency stdio MCP (Model Context Protocol) JSON-RPC 2.0 server."""

import json
import sys
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .auditor import audit_html, audit_path
from .rules import list_rules

PROTOCOL_VERSION = "2024-11-05"

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "audit_html",
        "description": (
            "Audit an HTML snippet or document for keyboard-only, single-switch, and "
            "mouth-stick accessibility issues (WCAG 2.2), returning score, grade, and fixes."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "html": {"type": "string", "description": "Raw HTML content to audit."},
                "source_name": {
                    "type": "string",
                    "description": "Optional display label for the snippet.",
                    "default": "<string>",
                },
            },
            "required": ["html"],
        },
    },
    {
        "name": "audit_path",
        "description": (
            "Audit a local HTML/template file or recursively scan a directory for "
            "keyboard and mouth-stick accessibility issues."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File or directory path to audit."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_rules",
        "description": "List all keyboard, switch, and mouth-stick accessibility rules with WCAG mappings.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


def _make_tool_result(payload: Any, is_error: bool = False) -> Dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, indent=2, ensure_ascii=False),
            }
        ],
        "isError": is_error,
    }


def handle_request(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    if msg_id is None:
        # Notification (e.g. notifications/initialized) requires no response
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "a11y-stick-mcp",
                    "version": __version__,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "audit_html":
                html = args.get("html")
                if not isinstance(html, str):
                    return {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": _make_tool_result({"error": "Missing required string parameter 'html'."}, is_error=True),
                    }
                res = audit_html(html, source_name=str(args.get("source_name", "<string>")))
                return {"jsonrpc": "2.0", "id": msg_id, "result": _make_tool_result(res)}

            if name == "audit_path":
                path_val = args.get("path")
                if not isinstance(path_val, str) or not path_val.strip():
                    return {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": _make_tool_result({"error": "Missing required string parameter 'path'."}, is_error=True),
                    }
                res = audit_path(path_val)
                return {"jsonrpc": "2.0", "id": msg_id, "result": _make_tool_result(res)}

            if name == "list_rules":
                return {"jsonrpc": "2.0", "id": msg_id, "result": _make_tool_result({"rules": list_rules()})}

            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": _make_tool_result({"error": str(exc)}, is_error=True),
            }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_message(stream) -> Tuple[Optional[Dict[str, Any]], bool]:
    """Read either a Content-Length framed or newline-delimited JSON-RPC message.

    Returns (message_dict_or_None, used_content_length_framing).
    """
    while True:
        first_line = stream.readline()
        if not first_line:
            return None, False
        stripped = first_line.strip()
        if not stripped:
            continue

        if stripped.lower().startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stream.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stream.read(length)
            return json.loads(body.decode("utf-8")), True

        return json.loads(stripped.decode("utf-8")), False


def _write_message(stream, response: Dict[str, Any], use_content_length: bool) -> None:
    raw = json.dumps(response, ensure_ascii=False).encode("utf-8")
    if use_content_length:
        header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
        stream.write(header + raw)
    else:
        stream.write(raw + b"\n")
    stream.flush()


def serve_stdio(in_stream=None, out_stream=None) -> int:
    """Run the stdio JSON-RPC 2.0 MCP server loop."""
    inp = in_stream if in_stream is not None else sys.stdin.buffer
    out = out_stream if out_stream is not None else sys.stdout.buffer
    while True:
        try:
            msg, framed = _read_message(inp)
        except (ValueError, json.JSONDecodeError) as exc:
            _write_message(
                out,
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
                use_content_length=False,
            )
            continue
        if msg is None:
            return 0
        resp = handle_request(msg)
        if resp is not None:
            _write_message(out, resp, use_content_length=framed)


def main() -> int:
    return serve_stdio()
