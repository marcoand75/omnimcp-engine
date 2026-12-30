import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from omnimcp.mcp_engine import MCPEngine
from omnimcp.mcp_server import MCPServer
from omnimcp.settings import ApiKeysSettings
from omnimcp.tools import (
    ExecuteToolTool,
    GetServerInfoTool,
    ListServerToolsTool,
    PollTaskResultTool,
)
from omnimcp.types import McpServerDescription, McpServersConfig, McpServerToolDescription, McpStartupConfig


def _make_settings(tmp_path, **overrides):
    data = {
        "CONFIG_PATH": "mcp-servers.example.json",
        "TOOL_OFFLOADED_DATA_PATH": str(tmp_path / "offload"),
        "QDRANT_DATA_PATH": ":memory:",
        "DIMENSIONS": 4,
    }
    data.update(overrides)
    return ApiKeysSettings(**data)


def _make_config():
    return McpServersConfig(
        mcpServers={
            "fs": McpStartupConfig(
                command="npx",
                args=["-y", "server-fs"],
                hints=["read files"],
                blocked_tools=["delete_file"],
            ),
            "ignored_srv": McpStartupConfig(
                command="npx",
                ignore=True,
            ),
        }
    )


async def test_engine_guards_and_autostart_flag(tmp_path):
    settings = _make_settings(tmp_path, MCP_TOOL_AUTOSTART=False)
    config = _make_config()

    async with MCPEngine(api_keys_settings=settings, mcp_config=config, mode="serve") as engine:
        assert engine.get_server_state("fs") == "stopped"
        assert engine.get_server_state("nonexistent") == "unknown"
        assert engine.get_server_hints("fs") == ["read files"]
        assert engine.is_tool_blocked("fs", "delete_file") is True
        assert engine.is_server_ignored("ignored_srv") is True

        with pytest.raises(ValueError, match="not found in config"):
            await engine.execute_tool("unknown", "t")

        with pytest.raises(PermissionError, match="ignored"):
            await engine.execute_tool("ignored_srv", "t")

        with pytest.raises(PermissionError, match="blocked"):
            await engine.execute_tool("fs", "delete_file")

        with pytest.raises(RuntimeError, match="not running"):
            await engine.execute_tool("fs", "read_file")


async def test_engine_concurrent_start_and_background_queue_tracking(tmp_path, monkeypatch):
    settings = _make_settings(tmp_path, MCP_TOOL_AUTOSTART=True, BACKGROUND_MCP_TOOL_QUEUE_MAX_SUBSCRIBERS=1)
    config = _make_config()

    async with MCPEngine(api_keys_settings=settings, mcp_config=config, mode="serve") as engine:
        starts = 0

        async def fake_bg_server(server_name, mcp_startup_config, timeout=50):
            nonlocal starts
            starts += 1
            await asyncio.sleep(0.05)
            engine._set_server_state(server_name, "RUNNING")
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                pass

        monkeypatch.setattr(engine, "background_mcp_server", fake_bg_server)

        res1, res2 = await asyncio.gather(
            engine.start_mcp_server("fs"),
            engine.start_mcp_server("fs"),
        )
        assert res1[0] is True and res2[0] is True
        assert starts == 1
        assert engine.get_server_state("fs") == "running"

        # Background execution with delayed worker to verify queued_tasks tracking
        release_worker = asyncio.Event()

        async def slow_handle_tool_call(**kwargs):
            await release_worker.wait()
            return [{"type": "text", "text": "done!"}]

        monkeypatch.setattr(engine, "handle_tool_call", slow_handle_tool_call)

        queued_reply = await engine.execute_tool("fs", "read_file", {"path": "a"}, in_background=True)
        # Extract UUID from message
        task_id = queued_reply[0]["text"].split("task ID ")[1].rstrip(".")

        # Immediately poll before worker finishes (or even before dequeued) -> must NOT say "not found"
        is_done, content, err = await engine.poll_task_result(task_id)
        assert is_done is False
        assert err is None

        release_worker.set()
        for _ in range(50):
            is_done, content, err = await engine.poll_task_result(task_id)
            if is_done:
                break
            await asyncio.sleep(0.02)

        assert is_done is True
        assert err is None
        assert content == [{"type": "text", "text": "done!"}]

        await engine.shutdown_mcp_server("fs")
        assert engine.get_server_state("fs") == "stopped"


async def test_tools_pagination_formatting_and_server_lifespan(tmp_path):
    settings = _make_settings(tmp_path)
    config = _make_config()

    async with MCPEngine(api_keys_settings=settings, mcp_config=config, mode="serve") as engine:
        # Verify lifespan works cleanly with 0 indexed servers
        server = MCPServer(engine)
        async with server.lifespan(server.mcp):
            assert server.indexed_servers == []

        # Add server + 3 tools to test pagination and tool wrappers
        await engine.index_service.add_server(
            "fs",
            McpServerDescription(title="FS", summary="FS", capabilities=None or [], limitations=[]),
            [1.0, 0.0, 0.0, 0.0],
            nb_tools=3,
        )
        for name in ("t1", "t2", "t3"):
            await engine.index_service.add_tool(
                server_name="fs",
                tool_name=name,
                tool_description="desc",
                tool_schema={"type": "object"},
                embedding=[1.0, 0.0, 0.0, 0.0],
                enhanced_tool=McpServerToolDescription(title=name, summary=name, utterances=[name]),
            )

        # ListServerToolsTool must forward limit and offset
        list_tool = ListServerToolsTool(engine)
        page1 = await list_tool("fs", limit=2)
        item_blocks = [b for b in page1.content if b.text.startswith("{")]
        assert len(item_blocks) == 2
        guidance_text = page1.content[-1].text
        assert "\n• Use offset " in guidance_text

        # PollTaskResultTool must use real newlines (no literal \\n)
        poll_tool = PollTaskResultTool(engine)
        engine.queued_tasks.add("fake-task")
        pending_res = await poll_tool("fake-task")
        assert "\\n" not in pending_res.content[1].text
        assert "\n" in pending_res.content[1].text

        # GetServerInfoTool handles None capabilities/limitations safely
        orig_get_server = engine.index_service.get_server
        engine.index_service.get_server = AsyncMock(
            return_value={"title": "FS", "nb_tools": 0, "summary": "S", "capabilities": None, "limitations": None}
        )
        info_tool = GetServerInfoTool(engine)
        info_res = await info_tool("fs")
        assert "Server: fs" in info_res.content[0].text
        engine.index_service.get_server = orig_get_server

        # ExecuteToolTool invalid JSON string handling
        exec_tool = ExecuteToolTool(engine)
        bad_json = await exec_tool("fs", "t1", arguments="{bad")
        assert "not valid JSON" in bad_json.content[0].text

        # Verify semantic_router search_tools keeps enhanced=False when enhanced=None
        async with server.lifespan(server.mcp):
            server.search_tools = AsyncMock(return_value=SimpleNamespace(content=[]))
            tools_dict = await server.mcp.get_tools()
            router_fn = tools_dict["semantic_router"].fn
            await router_fn(operation="search_tools", query="read files", enhanced=None)
            assert server.search_tools.await_args.kwargs["enhanced"] is False


async def test_index_handles_cancelled_error_from_single_server(tmp_path, monkeypatch):
    settings = _make_settings(tmp_path)
    config = McpServersConfig(
        mcpServers={
            "already": McpStartupConfig(command="npx"),
            "broken_http": McpStartupConfig(url="https://example.invalid/mcp"),
        }
    )

    async with MCPEngine(api_keys_settings=settings, mcp_config=config, mode="serve") as engine:
        await engine.index_service.add_server(
            "already",
            McpServerDescription(title="Already", summary="Already", capabilities=[], limitations=[]),
            [1.0, 0.0, 0.0, 0.0],
            nb_tools=2,
        )

        async def fake_index(server_name, startup_config):
            if server_name == "broken_http":
                raise asyncio.CancelledError("HTTP task group cancelled")
            return 1

        monkeypatch.setattr(engine, "index_single_mcp_server", fake_index)
        # Must NOT raise TypeError: unsupported operand type(s) for +=: 'int' and 'CancelledError'
        await engine.index_mcp_servers()
