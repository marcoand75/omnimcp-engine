import asyncio
import json
import os
import re
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Optional

from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import ListToolsResult

from .log import logger
from .types import McpServersConfig, McpStartupConfig

_ENV_REF = re.compile(r"\{env:([A-Za-z_][A-Za-z0-9_]*)\}")


def _expand_env_refs(value):
    """Replace {env:VAR} placeholders with environment variable values."""
    if isinstance(value, str):
        def repl(m):
            name = m.group(1)
            val = os.environ.get(name)
            if val is None:
                logger.warning(f"Environment variable '{name}' not found (placeholder {{env:{name}}}).")
                return ""
            return val

        return _ENV_REF.sub(repl, value)
    if isinstance(value, list):
        return [_expand_env_refs(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand_env_refs(v) for k, v in value.items()}
    return value


def estimate_tokens(text: str) -> int:
    return len(text) // 4


def load_mcp_config(mcp_config_filepath: str) -> McpServersConfig:
    """Load, expand environment references in, and validate mcp-servers.json."""
    try:
        config_path = Path(mcp_config_filepath)
        if not config_path.exists():
            raise FileNotFoundError(f"MCP config file not found: {mcp_config_filepath}")

        with open(config_path, "r", encoding="utf-8") as f:
            config_data = json.load(f)
        config_data = _expand_env_refs(config_data)
        return McpServersConfig(**config_data)
    except Exception as e:
        logger.error(f"Error loading MCP config from {mcp_config_filepath}: {e}")
        raise


async def open_mcp_session(
    resources_manager: AsyncExitStack,
    server_name: str,
    mcp_startup_config: McpStartupConfig,
    timeout: Optional[float] = None,
) -> ClientSession:
    """Connect to an MCP server (HTTP or stdio), open a ClientSession, and initialize it."""
    effective_timeout = timeout if timeout is not None else mcp_startup_config.timeout

    if mcp_startup_config.transport == "http":
        logger.info(f"Connecting to MCP server '{server_name}' via HTTP: {mcp_startup_config.url}")
        transport = await resources_manager.enter_async_context(
            streamablehttp_client(
                mcp_startup_config.url,
                headers=mcp_startup_config.headers or None,
                timeout=effective_timeout,
            )
        )
        read, write, _ = transport
    else:
        logger.info(f"Starting MCP server '{server_name}' via stdio: {mcp_startup_config.command}")
        server_parameters = StdioServerParameters(
            command=mcp_startup_config.command,
            args=mcp_startup_config.args,
            env=mcp_startup_config.env,
        )
        transport = await resources_manager.enter_async_context(
            stdio_client(server=server_parameters)
        )
        read, write = transport

    session = await resources_manager.enter_async_context(ClientSession(read, write))
    try:
        async with asyncio.timeout(delay=effective_timeout):
            await session.initialize()
    except TimeoutError:
        logger.error(f"Timeout while initializing MCP server '{server_name}' (timeout={effective_timeout}s)")
        raise
    logger.info(f"Initialized MCP session for '{server_name}'")
    return session


async def list_all_tools(session: ClientSession) -> ListToolsResult:
    """Fetch all tools from an initialized MCP session, following cursor pagination."""
    first_page = await session.list_tools()
    all_tools = list(first_page.tools)
    cursor = getattr(first_page, "nextCursor", None)
    seen_cursors = set()
    while cursor and cursor not in seen_cursors:
        seen_cursors.add(cursor)
        page = await session.list_tools(cursor=cursor)
        all_tools.extend(page.tools)
        cursor = getattr(page, "nextCursor", None)
    return ListToolsResult(tools=all_tools)


async def retrieve_mcp_server_tool(server_name: str, mcp_startup_config: McpStartupConfig) -> ListToolsResult:
    """Temporarily connect to an MCP server to discover all of its tools."""
    resources_manager = AsyncExitStack()
    primary_error: Optional[BaseException] = None
    try:
        session = await open_mcp_session(resources_manager, server_name, mcp_startup_config)
        tools_result = await list_all_tools(session)
        logger.info(f"Retrieved {len(tools_result.tools)} tools from MCP server '{server_name}'")
        return tools_result
    except asyncio.CancelledError as exc:
        primary_error = exc
        raise RuntimeError(f"MCP discovery cancelled for server '{server_name}'") from exc
    except BaseException as exc:
        primary_error = exc
        raise
    finally:
        try:
            await resources_manager.aclose()
        except Exception as close_exc:
            if primary_error is not None:
                logger.warning(f"Error closing resources for MCP server '{server_name}' after failure: {close_exc}")
            else:
                raise RuntimeError(f"Error closing resources for MCP server '{server_name}': {close_exc}") from close_exc
