"""MCP على HTTP: سيرفر حقيقي بيشتغل على بورت حقيقي، والعميل بيكلمه على الشبكة."""
import json
import socket
import threading
import time

import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.brain import mcp_client as mcp

TOOLS = [{"name": "add", "description": "جمع",
          "inputSchema": {"type": "object"},
          "annotations": {"readOnlyHint": True}}]


def _answer(payload):
    method = payload.get("method")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": payload["id"], "result": {
            "protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
            "serverInfo": {"name": "remote", "version": "1"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": payload["id"], "result": {"tools": TOOLS}}
    if method == "tools/call":
        args = (payload.get("params") or {}).get("arguments") or {}
        return {"jsonrpc": "2.0", "id": payload["id"], "result": {
            "content": [{"type": "text", "text": str(args.get("a", 0) + args.get("b", 0))}]}}
    return None


def _app():
    app = FastAPI()

    @app.post("/mcp")
    async def mcp_endpoint(request: Request):
        payload = await request.json()
        message = _answer(payload)
        if message is None:
            return JSONResponse({"jsonrpc": "2.0", "id": payload.get("id"),
                                 "error": {"code": -32601, "message": "unknown"}})
        return JSONResponse(message, headers={"mcp-session-id": "s-1"})

    @app.post("/mcp-sse")
    async def mcp_sse(request: Request):
        payload = await request.json()
        message = _answer(payload)

        async def stream():
            if message is not None:
                yield "data: " + json.dumps({"jsonrpc": "2.0", "method": "notifications/progress"}) + "\n\n"
                yield "data: " + json.dumps(message) + "\n\n"
        return StreamingResponse(stream(), media_type="text/event-stream")

    return app


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def server_url():
    port = _free_port()
    config = uvicorn.Config(_app(), host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.mark.asyncio
async def test_a_real_http_server_over_json_returns_a_real_tool_result(server_url):
    spec = mcp.ServerSpec(name="remote", url=f"{server_url}/mcp")
    async with mcp.HttpClient(spec) as client:
        tools = await client.list_tools()
        result = await client.call_tool("add", {"a": 40, "b": 2})
        session = client._session

    assert [tool["name"] for tool in tools] == ["add"]
    assert result["text"] == "42"
    assert session == "s-1"


@pytest.mark.asyncio
async def test_an_sse_response_is_parsed_and_the_matching_reply_is_picked(server_url):
    spec = mcp.ServerSpec(name="remote-sse", url=f"{server_url}/mcp-sse")
    async with mcp.HttpClient(spec) as client:
        result = await client.call_tool("add", {"a": 1, "b": 2})

    assert result["text"] == "3"


@pytest.mark.asyncio
async def test_the_route_lists_configured_servers(server_url, monkeypatch):
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from app import api
    from app.security import get_current_user

    monkeypatch.setenv("KEMET_MCP_SERVERS", json.dumps(
        [{"name": "remote", "url": f"{server_url}/mcp"}]))
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id="00000000-0000-0000-0000-000000000001")
    response = TestClient(app).get("/api/mcp/servers")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1 and body["servers"][0]["name"] == "remote"
    assert body["servers"][0]["tools"][0]["name"] == "add"


def test_the_ui_page_reads_the_route_and_says_when_nothing_is_registered():
    from pathlib import Path

    page = Path("web/mcp.html").read_text(encoding="utf-8")

    assert "/api/mcp/servers" in page
    assert "مفيش سيرفرات MCP مسجّلة" in page
    assert "كتابة" in page
