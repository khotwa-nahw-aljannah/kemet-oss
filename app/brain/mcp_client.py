"""عميل MCP: كيميت يتكلم مع أي سيرفر MCP حقيقي.

البروتوكول JSON-RPC 2.0 على stdio (سطر JSON لكل رسالة)، زي ما المواصفات
بتقول: initialize ← notifications/initialized ← tools/list ← tools/call.
نسخة البروتوكول: 2025-06-18.

حدود مكتوبة عن قصد:
- stdio بس. نقل HTTP/SSE مش مبني.
- السيرفرات بتيجي من متغيّر بيئة `KEMET_MCP_SERVERS` (JSON)، مش من كلام
  الموديل: الموديل مايقدرش يشغّل أمر على السيرفر.
- `call_tool` بيرفض أي أداة مش معلّمة `readOnlyHint: true` إلا لو اتنادى
  بـ`allow_writes=True` صريح، لأن أداة MCP ممكن يكون ليها أثر.
- مخرجات الأداة بتتقص عند ٨٠٠٠ حرف (نفس سقف مخرجات الأدوات في التطبيق).
"""
from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass, field

PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "kemet", "version": "1.0"}
MAX_TEXT = 8000
MAX_PAGES = 5
DEFAULT_TIMEOUT = 15.0


class MCPError(RuntimeError):
    """خطأ من السيرفر أو من النقل — برسالة مفهومة."""


@dataclass(frozen=True)
class ServerSpec:
    name: str
    command: str = ""
    args: tuple[str, ...] = ()
    env: dict = field(default_factory=dict)
    url: str = ""

    @property
    def transport(self) -> str:
        """http لو فيه url، وإلا stdio."""
        return "http" if self.url else "stdio"


def servers_from_env(value: str | None = None) -> list[ServerSpec]:
    """السيرفرات المسموحة، من `KEMET_MCP_SERVERS` (JSON array)."""
    raw = value if value is not None else os.environ.get("KEMET_MCP_SERVERS", "")
    if not str(raw or "").strip():
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise MCPError(f"KEMET_MCP_SERVERS مش JSON سليم: {exc}") from exc
    if not isinstance(parsed, list):
        raise MCPError("KEMET_MCP_SERVERS لازم يكون قايمة من {name, command, args}")
    specs: list[ServerSpec] = []
    for item in parsed:
        if not isinstance(item, dict):
            raise MCPError("كل سيرفر لازم يكون object فيه name وcommand")
        name = str(item.get("name") or "").strip()
        command = str(item.get("command") or "").strip()
        url = str(item.get("url") or "").strip()
        if not name or (not command and not url):
            raise MCPError("سيرفر MCP لازم يكون فيه name و(command أو url)")
        if url and not url.startswith(("http://", "https://")):
            raise MCPError(f"url بتاع السيرفر {name} لازم يبدأ بـhttp")
        args = item.get("args") or []
        if not isinstance(args, list):
            raise MCPError(f"args بتاع السيرفر {name} لازم تكون قايمة")
        specs.append(ServerSpec(name=name, command=command,
                                args=tuple(str(a) for a in args),
                                env={str(k): str(v) for k, v in (item.get("env") or {}).items()},
                                url=url))
    return specs


def _text_of(result: dict) -> tuple[str, bool]:
    """نص المخرجات من رد tools/call، مع علامة الخطأ."""
    pieces: list[str] = []
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            pieces.append(str(item.get("text") or ""))
        elif isinstance(item, dict) and item.get("type") == "resource":
            resource = item.get("resource") or {}
            if resource.get("text"):
                pieces.append(str(resource["text"]))
    body = "\n".join(piece for piece in pieces if piece).strip()
    return body[:MAX_TEXT], bool(result.get("isError"))


class StdioClient:
    """سيرفر MCP واحد على stdio: دورة حياة كاملة من الفتح للقفل."""

    def __init__(self, spec: ServerSpec, *, timeout: float = DEFAULT_TIMEOUT):
        self.spec = spec
        self.timeout = timeout
        self._proc: asyncio.subprocess.Process | None = None
        self._next_id = 0
        self.server_info: dict = {}
        self.capabilities: dict = {}

    async def __aenter__(self) -> "StdioClient":
        await self.start()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def start(self) -> dict:
        env = {**os.environ, **self.spec.env}
        try:
            self._proc = await asyncio.create_subprocess_exec(
                self.spec.command, *self.spec.args,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, env=env)
        except (FileNotFoundError, PermissionError, OSError) as exc:
            raise MCPError(f"أمر سيرفر MCP مش موجود أو مش قابل للتنفيذ: "
                           f"{self.spec.command}") from exc
        result = await self._request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": CLIENT_INFO,
        })
        self.server_info = result.get("serverInfo") or {}
        self.capabilities = result.get("capabilities") or {}
        await self._notify("notifications/initialized")
        return result

    async def _write(self, payload: dict) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise MCPError("السيرفر مش مفتوح")
        self._proc.stdin.write((json.dumps(payload, ensure_ascii=False) + "\n").encode())
        await self._proc.stdin.drain()

    async def _read_message(self) -> dict:
        if self._proc is None or self._proc.stdout is None:
            raise MCPError("السيرفر مش مفتوح")
        line = await asyncio.wait_for(self._proc.stdout.readline(), timeout=self.timeout)
        if not line:
            raise MCPError("السيرفر قفل الاتصال قبل ما يرد")
        try:
            return json.loads(line.decode("utf-8", "replace"))
        except json.JSONDecodeError as exc:
            raise MCPError(f"رد السيرفر مش JSON: {line[:120]!r}") from exc

    async def _request(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        request_id = self._next_id
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        await self._write(payload)
        while True:
            try:
                message = await self._read_message()
            except asyncio.TimeoutError as exc:
                raise MCPError(f"السيرفر مردش على {method} في {self.timeout:.0f} ثانية") from exc
            if message.get("id") != request_id:
                continue  # إشعار أو رد قديم: بنتجاهله ونستنى ردنا
            if "error" in message:
                error = message.get("error") or {}
                raise MCPError(f"{method}: {error.get('message') or error}")
            return message.get("result") or {}

    async def _notify(self, method: str, params: dict | None = None) -> None:
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        await self._write(payload)

    async def list_tools(self) -> list[dict]:
        tools: list[dict] = []
        cursor = None
        for _page in range(MAX_PAGES):
            params = {"cursor": cursor} if cursor else {}
            result = await self._request("tools/list", params)
            for item in result.get("tools") or []:
                if isinstance(item, dict) and item.get("name"):
                    tools.append({"name": str(item["name"]),
                                  "description": str(item.get("description") or ""),
                                  "input_schema": item.get("inputSchema") or {},
                                  "read_only": bool((item.get("annotations") or {})
                                                    .get("readOnlyHint"))})
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    async def call_tool(self, name: str, arguments: dict | None = None, *,
                        allow_writes: bool = False) -> dict:
        tool_name = str(name or "").strip()
        if not tool_name:
            raise MCPError("اسم الأداة مطلوب")
        tools = {item["name"]: item for item in await self.list_tools()}
        if tool_name not in tools:
            raise MCPError(f"الأداة «{tool_name}» مش موجودة على سيرفر {self.spec.name}")
        if not tools[tool_name]["read_only"] and not allow_writes:
            raise MCPError(f"الأداة «{tool_name}» مش معلّمة قراءة بس — محتاجة أمر صريح")
        result = await self._request("tools/call",
                                     {"name": tool_name, "arguments": arguments or {}})
        body, is_error = _text_of(result)
        return {"server": self.spec.name, "tool": tool_name, "text": body,
                "is_error": is_error, "raw": result}

    async def close(self) -> None:
        if self._proc is None:
            return
        try:
            if self._proc.stdin is not None:
                self._proc.stdin.close()
            self._proc.terminate()
            await asyncio.wait_for(self._proc.wait(), timeout=5)
        except (ProcessLookupError, asyncio.TimeoutError):
            try:
                self._proc.kill()
            except ProcessLookupError:
                pass
        finally:
            self._proc = None


class HttpClient:
    """سيرفر MCP بعيد على Streamable HTTP (POST واحد للـendpoint).

    بيرد JSON أو SSE، والاتنين مدعومين زي ما المواصفات بتقول. بيعيد الجلسة
    مرة واحدة لو السيرفر قال 404 (session انتهت).
    """

    def __init__(self, spec: ServerSpec, *, timeout: float = DEFAULT_TIMEOUT):
        self.spec = spec
        self.timeout = timeout
        self._client = None
        self._session = ""
        self._version = PROTOCOL_VERSION
        self._next_id = 0
        self.server_info: dict = {}
        self.capabilities: dict = {}

    async def __aenter__(self) -> "HttpClient":
        await self.start()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def start(self) -> dict:
        import httpx

        self._client = httpx.AsyncClient(timeout=self.timeout)
        result = await self._request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": CLIENT_INFO,
        })
        self.server_info = result.get("serverInfo") or {}
        self.capabilities = result.get("capabilities") or {}
        self._version = str(result.get("protocolVersion") or PROTOCOL_VERSION)
        await self._notify("notifications/initialized")
        return result

    def _headers(self) -> dict:
        headers = {"accept": "application/json, text/event-stream",
                   "content-type": "application/json",
                   "mcp-protocol-version": self._version}
        if self._session:
            headers["mcp-session-id"] = self._session
        return headers

    async def _post(self, payload: dict):
        response = await self._client.post(self.spec.url, json=payload,
                                          headers=self._headers())
        if response.status_code == 404 and self._session:
            self._session = ""
            raise MCPError("session انتهت — محتاج initialize جديد")
        if response.status_code >= 400:
            raise MCPError(f"السيرفر رد HTTP {response.status_code}: "
                           f"{response.text[:160]}")
        session = response.headers.get("mcp-session-id")
        if session:
            self._session = session
        if payload.get("id") is None or response.status_code == 202:
            return None
        if "text/event-stream" in (response.headers.get("content-type") or ""):
            return _from_sse(response.text, payload.get("id"))
        if not response.text.strip():
            return None
        try:
            return response.json()
        except ValueError as exc:
            raise MCPError(f"رد السيرفر مش JSON: {response.text[:120]!r}") from exc

    async def _request(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        request_id = self._next_id
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        try:
            message = await self._post(payload)
        except MCPError as exc:
            if "session انتهت" in str(exc):
                await self.start()
                return await self._request(method, params)
            raise
        if message is None:
            raise MCPError(f"السيرفر مردش على {method}")
        if "error" in message:
            error = message.get("error") or {}
            raise MCPError(f"{method}: {error.get('message') or error}")
        return message.get("result") or {}

    async def _notify(self, method: str, params: dict | None = None) -> None:
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        await self._post(payload)

    async def list_tools(self) -> list[dict]:
        return await _list_tools(self)

    async def call_tool(self, name: str, arguments: dict | None = None, *,
                        allow_writes: bool = False) -> dict:
        return await _call_tool(self, name, arguments, allow_writes=allow_writes)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


def _from_sse(body: str, request_id) -> dict:
    """آخر JSON-RPC مطابق للطلب من ستريم SSE."""
    found = None
    for line in (body or "").splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        chunk = line[5:].strip()
        if not chunk:
            continue
        try:
            message = json.loads(chunk)
        except json.JSONDecodeError:
            continue
        if message.get("id") == request_id:
            found = message
    if found is None:
        raise MCPError("ستريم SSE مافيهوش رد مطابق للطلب")
    return found


async def _list_tools(client) -> list[dict]:
    tools: list[dict] = []
    cursor = None
    for _page in range(MAX_PAGES):
        result = await client._request("tools/list", {"cursor": cursor} if cursor else {})
        for item in result.get("tools") or []:
            if isinstance(item, dict) and item.get("name"):
                tools.append({"name": str(item["name"]),
                              "description": str(item.get("description") or ""),
                              "input_schema": item.get("inputSchema") or {},
                              "read_only": bool((item.get("annotations") or {})
                                                .get("readOnlyHint"))})
        cursor = result.get("nextCursor")
        if not cursor:
            break
    return tools


async def _call_tool(client, name: str, arguments: dict | None = None, *,
                     allow_writes: bool = False) -> dict:
    tool_name = str(name or "").strip()
    if not tool_name:
        raise MCPError("اسم الأداة مطلوب")
    tools = {item["name"]: item for item in await client.list_tools()}
    if tool_name not in tools:
        raise MCPError(f"الأداة «{tool_name}» مش موجودة على سيرفر {client.spec.name}")
    if not tools[tool_name]["read_only"] and not allow_writes:
        raise MCPError(f"الأداة «{tool_name}» مش معلّمة قراءة بس — محتاجة أمر صريح")
    result = await client._request("tools/call",
                                   {"name": tool_name, "arguments": arguments or {}})
    body, is_error = _text_of(result)
    return {"server": client.spec.name, "tool": tool_name, "text": body,
            "is_error": is_error, "raw": result}


def client_for(spec: ServerSpec, *, timeout: float = DEFAULT_TIMEOUT):
    """العميل المناسب حسب نوع السيرفر: stdio أو HTTP."""
    return HttpClient(spec, timeout=timeout) if spec.transport == "http" \
        else StdioClient(spec, timeout=timeout)


async def list_all(value: str | None = None, *, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """كل السيرفرات المسجّلة وأدواتها — قراءة بس، وأي سيرفر واقع مايكسرش الباقي."""
    servers = []
    for spec in servers_from_env(value):
        entry = {"name": spec.name, "tools": [], "error": ""}
        try:
            async with client_for(spec, timeout=timeout) as client:
                entry["tools"] = await client.list_tools()
                entry["server_info"] = client.server_info
        except MCPError as exc:
            entry["error"] = str(exc)
        servers.append(entry)
    return {"servers": servers, "count": len(servers)}
