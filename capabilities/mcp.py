"""Minimal MCP stdio transport for the read-only capability bridge.

Implements the JSON-RPC methods needed by OpenCode: initialize, ping,
tools/list, and tools/call. No execution or authorization tool is advertised.
"""
from __future__ import annotations

import json
import sys
from typing import Any, Mapping

from .runtime import OpenCodeCapabilityBridge


PROTOCOL_VERSION = "2025-03-26"
MAX_MESSAGE_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 256 * 1024

_TOOLS = [
    {
        "name": "capabilities_discover",
        "description": "Discover configured MentorKit capability descriptors. Read-only; does not execute anything.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "capabilities_select",
        "description": "Rank eligible capabilities from a previously discovered inventory snapshot. Selection is not authorization.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "snapshot_id": {"type": "string", "maxLength": 64},
                "query": {"type": "string", "minLength": 1, "maxLength": 512},
                "kind": {"type": "string", "maxLength": 128},
                "runtime": {"type": "string", "maxLength": 128},
                "platform": {"type": "string", "maxLength": 128},
                "repository": {"type": "string", "maxLength": 128},
                "available_inputs": {"type": "array", "items": {"type": "string", "maxLength": 128}, "maxItems": 50},
                "preferred_tags": {"type": "array", "items": {"type": "string", "maxLength": 128}, "maxItems": 30},
                "max_results": {"type": "integer", "minimum": 1, "maximum": 20},
            },
            "required": ["snapshot_id", "query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "capabilities_resolve",
        "description": "Resolve a capability from a pinned inventory snapshot. Returns a non-executable plan; never authorizes or executes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "snapshot_id": {"type": "string", "maxLength": 64},
                "capability_id": {"type": "string", "maxLength": 255},
                "inputs": {"type": "object", "maxProperties": 32},
                "inputs_by_capability": {"type": "object", "maxProperties": 16},
            },
            "required": ["snapshot_id", "capability_id"],
            "additionalProperties": False,
        },
    },
]


class CapabilityMCPServer:
    def __init__(self, bridge: OpenCodeCapabilityBridge):
        self._bridge = bridge

    @staticmethod
    def _error(request_id: object, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}

    def handle(self, message: object) -> dict[str, Any] | None:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return self._error(message.get("id") if isinstance(message, dict) else None, -32600, "Invalid Request")
        method = message.get("method")
        request_id = message.get("id")
        params = message.get("params", {})
        if not isinstance(method, str) or not isinstance(params, dict):
            return self._error(request_id, -32600, "Invalid Request")
        if request_id is None:
            # Notifications do not receive responses.
            return None
        if method == "initialize":
            requested = params.get("protocolVersion", PROTOCOL_VERSION)
            supported = {PROTOCOL_VERSION, "2024-11-05"}
            version = requested if isinstance(requested, str) and requested in supported else PROTOCOL_VERSION
            return {"jsonrpc": "2.0", "id": request_id, "result": {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "mentorkit-capabilities", "version": "0.1.0"},
                "instructions": "Read-only capability discovery, selection, and resolution. Execution and authorization are not exposed.",
            }}
        if method == "ping":
            return {"jsonrpc": "2.0", "id": request_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": _TOOLS}}
        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments", {})
            if not isinstance(name, str) or not isinstance(arguments, dict):
                return self._error(request_id, -32602, "Invalid tool arguments")
            try:
                if name == "capabilities_discover":
                    result = self._bridge.discover()
                elif name == "capabilities_select":
                    result = self._bridge.select(arguments)
                elif name == "capabilities_resolve":
                    result = self._bridge.resolve(arguments)
                else:
                    return self._error(request_id, -32602, "Unknown tool")
                content = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                if len(content.encode("utf-8")) > MAX_RESPONSE_BYTES:
                    raise ValueError("tool response exceeds the maximum size")
                return {"jsonrpc": "2.0", "id": request_id, "result": {
                    "content": [{"type": "text", "text": content}],
                    "isError": False,
                }}
            except (TypeError, ValueError, KeyError):
                return {"jsonrpc": "2.0", "id": request_id, "result": {
                    "content": [{"type": "text", "text": "Invalid or unsupported tool arguments."}],
                    "isError": True,
                }}
            except Exception:
                return {"jsonrpc": "2.0", "id": request_id, "result": {
                    "content": [{"type": "text", "text": "Capability operation failed; internal details were suppressed."}],
                    "isError": True,
                }}
        return self._error(request_id, -32601, "Method not found")

    def serve(self, stdin=None, stdout=None) -> None:
        source = stdin or sys.stdin.buffer
        target = stdout or sys.stdout.buffer
        while True:
            line = source.readline(MAX_MESSAGE_BYTES + 1)
            if not line:
                return
            if len(line) > MAX_MESSAGE_BYTES or not line.endswith(b"\n"):
                # A too-large/unterminated frame is discarded and the process
                # stops rather than parsing a truncated JSON-RPC message.
                return
            try:
                message = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                response = self._error(None, -32700, "Parse error")
            else:
                response = self.handle(message)
            if response is None:
                continue
            payload = json.dumps(response, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
            if len(payload) > MAX_RESPONSE_BYTES:
                payload = json.dumps(self._error(
                    response.get("id"), -32603, "Response exceeds the maximum size"
                )).encode("utf-8") + b"\n"
            target.write(payload)
            target.flush()
