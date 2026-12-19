"""عميل MCP: جولة حقيقية على سيرفر stdio حقيقي — مش mock."""
import json
import sys

import pytest

from app.brain import mcp_client as mcp

SERVER = [sys.executable, "-u", "tests/fixtures/mcp_demo_server.py"]


def _spec(name="demo"):
    return mcp.ServerSpec(name=name, command=SERVER[0], args=tuple(SERVER[1:]))


def test_servers_come_from_env_and_a_bad_entry_is_refused():
    specs = mcp.servers_from_env(json.dumps([{"name": "demo", "command": "python3",
                                             "args": ["-u", "x.py"]}]))

    assert specs and specs[0].name == "demo" and specs[0].args == ("-u", "x.py")
    assert mcp.servers_from_env("") == []
    with pytest.raises(mcp.MCPError):
        mcp.servers_from_env("{not json")
    with pytest.raises(mcp.MCPError):
        mcp.servers_from_env(json.dumps([{"name": "x"}]))


@pytest.mark.asyncio
async def test_a_real_stdio_server_lists_its_tools_with_schemas():
    async with mcp.StdioClient(_spec()) as client:
        tools = await client.list_tools()
        server_info = client.server_info

    names = [item["name"] for item in tools]
    assert names == ["add", "echo", "save_note"]
    assert tools[0]["input_schema"]["properties"]["a"]["type"] == "number"
    assert tools[0]["read_only"] is True
    assert tools[2]["read_only"] is False
    assert server_info["name"] == "demo"


@pytest.mark.asyncio
async def test_a_tool_call_returns_the_real_result_over_the_wire():
    async with mcp.StdioClient(_spec()) as client:
        added = await client.call_tool("add", {"a": 2, "b": 3})
        echoed = await client.call_tool("echo", {"text": "أهلاً كيميت"})

    assert added["text"] == "5" and added["is_error"] is False
    assert echoed["text"] == "أهلاً كيميت"
    assert added["server"] == "demo" and added["tool"] == "add"


@pytest.mark.asyncio
async def test_a_write_tool_is_refused_without_an_explicit_order():
    async with mcp.StdioClient(_spec()) as client:
        with pytest.raises(mcp.MCPError) as exc:
            await client.call_tool("save_note", {"text": "خ"})
        assert "أمر صريح" in str(exc.value)
        allowed = await client.call_tool("save_note", {"text": "خ"}, allow_writes=True)

    assert allowed["is_error"] is True


@pytest.mark.asyncio
async def test_an_unknown_tool_is_refused_before_any_call():
    async with mcp.StdioClient(_spec()) as client:
        with pytest.raises(mcp.MCPError) as exc:
            await client.call_tool("nope", {})

    assert "مش موجودة" in str(exc.value)


@pytest.mark.asyncio
async def test_a_server_that_never_answers_times_out_clearly():
    spec = mcp.ServerSpec(name="silent", command=sys.executable,
                          args=("-u", "-c", "import sys; sys.stdin.read()"))
    client = mcp.StdioClient(spec, timeout=0.7)
    with pytest.raises(mcp.MCPError) as exc:
        await client.start()      # initialize بيعلّق → لازم يقفل بمهلة واضحة
    await client.close()

    assert "مردش" in str(exc.value)


@pytest.mark.asyncio
async def test_a_missing_command_is_reported_not_crashed():
    spec = mcp.ServerSpec(name="ghost", command="kemet-no-such-command")
    with pytest.raises(mcp.MCPError) as exc:
        await mcp.StdioClient(spec).start()

    assert "مش موجود" in str(exc.value)


@pytest.mark.asyncio
async def test_list_all_reads_every_server_and_a_broken_one_does_not_stop_the_rest():
    value = json.dumps([
        {"name": "demo", "command": SERVER[0], "args": SERVER[1:]},
        {"name": "ghost", "command": "kemet-no-such-command"},
    ])
    out = await mcp.list_all(value)

    assert out["count"] == 2
    by_name = {item["name"]: item for item in out["servers"]}
    assert [t["name"] for t in by_name["demo"]["tools"]] == ["add", "echo", "save_note"]
    assert "مش موجود" in by_name["ghost"]["error"]


def test_the_tools_are_reachable_from_the_executor_with_real_servers(monkeypatch):
    import asyncio

    from app import tool_executor

    monkeypatch.setenv("KEMET_MCP_SERVERS", json.dumps(
        [{"name": "demo", "command": SERVER[0], "args": SERVER[1:]}]))
    listed = asyncio.run(tool_executor.execute("mcp.servers", {}))
    called = asyncio.run(tool_executor.execute(
        "mcp.call", {"server": "demo", "tool": "add", "arguments": {"a": 7, "b": 8}}))

    assert listed["count"] == 1
    assert "add" in listed["text"]
    assert called["text"] == "15" and called["is_error"] is False


def test_with_no_servers_registered_the_tool_says_so(monkeypatch):
    import asyncio

    from app import tool_executor

    monkeypatch.setenv("KEMET_MCP_SERVERS", "")
    out = asyncio.run(tool_executor.execute("mcp.servers", {}))

    assert out["count"] == 0 and "مفيش سيرفرات MCP" in out["text"]
