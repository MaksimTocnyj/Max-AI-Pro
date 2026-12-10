"""Minimal MCP Streamable HTTP client.

Only remote HTTPS MCP endpoints are supported. Local stdio servers are intentionally
not launched by the API process; configure trusted remote servers via MCP_SERVERS_JSON.
"""
import ipaddress
import json
import socket
from urllib.parse import urlparse

import httpx

PROTOCOL_VERSION = "2025-03-26"


def _validate_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("MCP endpoint must be an HTTPS URL without embedded credentials")
    host = parsed.hostname.lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith(".local"):
        raise ValueError("Local and metadata MCP endpoints are not allowed")
    try:
        addresses = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError("MCP endpoint hostname could not be resolved") from exc
    for item in addresses:
        ip = ipaddress.ip_address(item[4][0])
        if not ip.is_global:
            raise ValueError("MCP endpoint must resolve only to public IP addresses")


def configured_servers():
    from . import config
    try:
        value = json.loads(config.MCP_SERVERS_JSON or "[]")
    except json.JSONDecodeError as exc:
        raise ValueError("MCP_SERVERS_JSON must be valid JSON") from exc
    if not isinstance(value, list):
        raise ValueError("MCP_SERVERS_JSON must be a JSON array")
    for server in value:
        if not isinstance(server, dict) or not server.get("name") or not server.get("url"):
            raise ValueError("Each MCP server needs name and url")
        _validate_url(server["url"])
    return value


async def _rpc(client, server, method, params=None, session=None, request_id=1):
    headers = {"Accept": "application/json, text/event-stream", **server.get("headers", {})}
    if session:
        headers["MCP-Session-Id"] = session
        headers["MCP-Protocol-Version"] = PROTOCOL_VERSION
    payload = {"jsonrpc": "2.0", "method": method}
    if request_id is not None:
        payload["id"] = request_id
    if params is not None:
        payload["params"] = params
    response = await client.post(server["url"], headers=headers, json=payload)
    response.raise_for_status()
    new_session = response.headers.get("MCP-Session-Id", session)
    body = response.text.strip()
    if body.startswith("event:") or "\ndata:" in body:
        data_lines = [line[5:].strip() for line in body.splitlines() if line.startswith("data:")]
        body = data_lines[-1] if data_lines else ""
    if not body:
        return {}, new_session
    return response.json() if "application/json" in response.headers.get("content-type", "") else json.loads(body), new_session


async def _session(server):
    timeout = httpx.Timeout(30, connect=8)
    client = httpx.AsyncClient(timeout=timeout, follow_redirects=False)
    try:
        init, session = await _rpc(client, server, "initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "Max AI", "version": "1.2.0"},
        }, request_id=1)
        if "error" in init:
            raise RuntimeError(init["error"].get("message", "MCP initialization failed"))
        await _rpc(client, server, "notifications/initialized", session=session, request_id=None)
        return client, session
    except Exception:
        await client.aclose()
        raise


async def list_tools():
    result = []
    errors = []
    for server in configured_servers():
        try:
            client, session = await _session(server)
            try:
                payload, _ = await _rpc(client, server, "tools/list", session=session, request_id=3)
                for tool in payload.get("result", {}).get("tools", []):
                    result.append({
                        "server": server["name"],
                        "name": tool["name"],
                        "description": tool.get("description", ""),
                        "inputSchema": tool.get("inputSchema", {"type": "object", "properties": {}}),
                        "readOnly": bool(tool.get("annotations", {}).get("readOnlyHint", False)),
                    })
            finally:
                await client.aclose()
        except Exception as exc:
            errors.append({"server": server.get("name", "unknown"), "error": str(exc)[:300]})
    return result, errors


async def call_tool(server_name, tool_name, arguments):
    matches = [s for s in configured_servers() if s["name"] == server_name]
    if len(matches) != 1:
        raise ValueError("Unknown or ambiguous MCP server")
    client, session = await _session(matches[0])
    try:
        payload, _ = await _rpc(client, matches[0], "tools/call", {
            "name": tool_name, "arguments": arguments,
        }, session=session, request_id=4)
        if "error" in payload:
            raise RuntimeError(payload["error"].get("message", "MCP tool call failed"))
        return payload.get("result", {})
    finally:
        await client.aclose()
