import json
from contextlib import AsyncExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from mcp.types import ListToolsResult, Tool
from pydantic import ValidationError

from omnimcp.types import McpStartupConfig
from omnimcp.utilities import estimate_tokens, list_all_tools, load_mcp_config, retrieve_mcp_server_tool


def test_mcp_startup_config_transport_and_validation():
    stdio_cfg = McpStartupConfig(command="npx", args=["-y", "server"])
    assert stdio_cfg.transport == "stdio"

    http_cfg = McpStartupConfig(url="https://example.com/mcp")
    assert http_cfg.transport == "http"

    with pytest.raises(ValidationError):
        McpStartupConfig(command="npx", url="https://example.com/mcp")

    with pytest.raises(ValidationError):
        McpStartupConfig()

    with pytest.raises(ValidationError):
        McpStartupConfig(command="npx", timeout=0)


def test_load_mcp_config_utf8_and_env_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_MCP_TOKEN", "tok-123")
    monkeypatch.delenv("MISSING_VAR", raising=False)

    cfg_file = tmp_path / "mcp-servers.json"
    cfg_file.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "my_srv": {
                        "url": "https://example.com/mcp",
                        "headers": {
                            "Authorization": "Bearer {env:TEST_MCP_TOKEN}",
                            "X-Missing": "{env:MISSING_VAR}",
                        },
                        "hints": ["Caffè & più — utf8 ok"],
                    }
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    loaded = load_mcp_config(str(cfg_file))
    srv = loaded.mcpServers["my_srv"]
    assert srv.headers["Authorization"] == "Bearer tok-123"
    assert srv.headers["X-Missing"] == ""
    assert srv.hints == ["Caffè & più — utf8 ok"]


def test_load_mcp_config_missing_file():
    with pytest.raises(FileNotFoundError):
        load_mcp_config("nonexistent_mcp_servers.json")


def test_estimate_tokens():
    assert estimate_tokens("abcd" * 5) == 5


async def test_list_all_tools_follows_pagination():
    tool1 = Tool(name="t1", description="one", inputSchema={"type": "object"})
    tool2 = Tool(name="t2", description="two", inputSchema={"type": "object"})

    session = AsyncMock()
    session.list_tools = AsyncMock(
        side_effect=[
            SimpleNamespace(tools=[tool1], nextCursor="page-2"),
            SimpleNamespace(tools=[tool2], nextCursor=None),
        ]
    )

    result = await list_all_tools(session)
    assert [t.name for t in result.tools] == ["t1", "t2"]
    assert session.list_tools.await_count == 2


async def test_retrieve_mcp_server_tool_preserves_primary_error(monkeypatch):
    async def failing_open(*args, **kwargs):
        raise TimeoutError("init timed out")

    async def failing_close(self):
        raise RuntimeError("cleanup boom")

    monkeypatch.setattr("omnimcp.utilities.open_mcp_session", failing_open)
    monkeypatch.setattr(AsyncExitStack, "aclose", failing_close)

    cfg = McpStartupConfig(command="npx")
    with pytest.raises(TimeoutError, match="init timed out"):
        await retrieve_mcp_server_tool("srv", cfg)
