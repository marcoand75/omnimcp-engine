import hmac
from contextlib import asynccontextmanager
from typing import Annotated, List, Literal, Optional

import yaml
from fastmcp import FastMCP
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from .log import logger
from .mcp_engine import MCPEngine
from .tools import (
    ExecuteToolTool,
    GetContentTool,
    GetServerInfoTool,
    GetToolDetailsTool,
    ListRunningServersTool,
    ListServerToolsTool,
    ManageServerTool,
    PollTaskResultTool,
    SearchTools,
)


class _AuthTokenMiddleware(BaseHTTPMiddleware):
    """Optional Bearer / X-API-Key guard for network-exposed OmniMCP HTTP servers."""

    def __init__(self, app, token: str):
        super().__init__(app)
        self._token = token

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        provided = ""
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            provided = auth_header[7:].strip()
        if not provided:
            provided = request.headers.get("x-api-key", "").strip()
        if not provided or not hmac.compare_digest(provided, self._token):
            return JSONResponse(
                {"error": "Unauthorized", "detail": "Missing or invalid Bearer / X-API-Key token."},
                status_code=401,
            )
        return await call_next(request)


class MCPServer:
    """FastMCP gateway exposing the single `semantic_router` meta-tool."""

    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine
        self.indexed_servers: List[str] = []
        self.ignore_servers: Optional[List[str]] = None
        self.mcp = FastMCP(
            name="omnimcp",
            instructions="""
            OmniMCP discovers and executes tools across all your MCP servers from a single entry point.
            Practical workflow:
            1. search_tools(query) — find the tool or server you need (semantic search).
            2. get_tool_details(server_name, tool_name) — read the input schema and required arguments.
            3. execute_tool(server_name, tool_name, arguments) — run it. The server is started
               automatically when needed, so a separate manage_server(start) call is optional.
            4. For long running tools: execute_tool(..., in_background=true) then poll_task_result(task_id).
            5. Big outputs are offloaded: the result tells you the ref_id and how to fetch it
               with get_content(ref_id, chunk_index).

            Notes:
            - Only services/tools are indexed (scope=['tool']); 'prompt' and 'resource' scopes are not supported yet.
            - search_tools(enhanced=true) rewrites the query with an LLM: use it only for vague queries,
              it is disabled by default to keep searches fast and precise.
            - state (stopped/starting/running/failed), blocked tools and ignored servers are reported
              in every result, so you never call a tool that cannot run.
            """,
            lifespan=self.lifespan,
        )
        self._register_http_routes()

    def _stats_snapshot(self) -> dict:
        settings = self.mcp_engine.api_keys_settings
        try:
            from importlib.metadata import version as pkg_version
            ver = pkg_version("omnimcp")
        except Exception:
            ver = "0.3.1"
        queue_size = 0
        if hasattr(self.mcp_engine, "priority_queue"):
            queue_size = self.mcp_engine.priority_queue.qsize()
        return self.mcp_engine.usage_tracker.snapshot(
            server_states=self.mcp_engine.server_states() if hasattr(self.mcp_engine, "mcp_server_states") else {},
            indexed_servers=self.indexed_servers,
            ignored_servers=self.ignore_servers,
            host=settings.HOST,
            port=settings.PORT,
            transport=settings.TRANSPORT,
            qdrant_mode=self.mcp_engine.qdrant_mode(),
            queue_size=queue_size,
            version=ver,
            auth_required=bool(settings.OMNIMCP_AUTH_TOKEN),
        )

    def _register_http_routes(self) -> None:
        @self.mcp.custom_route("/health", methods=["GET"], include_in_schema=False)
        async def health(_request: Request) -> JSONResponse:
            snap = self._stats_snapshot()
            return JSONResponse({
                "status": "ok",
                "version": snap["version"],
                "uptime_s": snap["uptime_s"],
                "transport": snap["transport"],
                "host": snap["host"],
                "port": snap["port"],
                "qdrant_mode": snap["qdrant_mode"],
                "auth_required": snap["auth_required"],
                "indexed_servers": snap["indexed_servers_count"],
                "running_servers": snap["running_servers_count"],
                "indexed_tools": snap["indexed_tools_count"],
            })

        @self.mcp.custom_route("/stats", methods=["GET"], include_in_schema=False)
        async def stats(_request: Request) -> JSONResponse:
            return JSONResponse(self._stats_snapshot())

    async def run_server(self, transport: str, host: Optional[str] = None, port: Optional[int] = None):
        match transport:
            case "stdio":
                await self.mcp.run_async(transport="stdio")
            case "http":
                if host is None or port is None:
                    logger.error("Host and port must be specified for HTTP transport")
                    raise ValueError("Host and port must be specified for HTTP transport")
                token = self.mcp_engine.api_keys_settings.OMNIMCP_AUTH_TOKEN
                if token:
                    import uvicorn
                    from starlette.middleware import Middleware

                    app = self.mcp.http_app(
                        middleware=[Middleware(_AuthTokenMiddleware, token=token)],
                    )
                    config = uvicorn.Config(app, host=host, port=port, log_level="info")
                    server = uvicorn.Server(config)
                    logger.info(f"HTTP auth enabled (Bearer / X-API-Key) on http://{host}:{port}")
                    await server.serve()
                else:
                    await self.mcp.run_async(transport="http", host=host, port=port)
            case _:
                logger.error(f"Unsupported transport: {transport}")
                raise ValueError(f"Unsupported transport: {transport}")

    @asynccontextmanager
    async def lifespan(self, mcp: FastMCP):
        self.register_tools()
        self.ignore_servers = self.mcp_engine.list_servers_to_ignore()
        total_servers = await self.mcp_engine.index_service.nb_servers(ignore_servers=self.ignore_servers)
        logger.info(f"MCP Server starting with {total_servers} indexed servers.")

        servers = []
        if total_servers > 0:
            offset = None
            while True:
                page, offset = await self.mcp_engine.index_service.list_servers(
                    limit=max(total_servers, 100),
                    offset=offset,
                    ignore_servers=self.ignore_servers,
                )
                servers.extend(page)
                if offset is None:
                    break

        indexed_servers = []
        indexed_tool_counts = {}
        for payload in servers:
            server_name = payload.get("server_name")
            nb_tools = int(payload.get("nb_tools", 0) or 0)
            if server_name:
                indexed_tool_counts[server_name] = nb_tools
            item = {
                "server_name": server_name,
                "title": payload.get("title"),
                "nb_tools": nb_tools,
            }
            blocked_tools = self.mcp_engine.get_blocked_tools(server_name)
            if blocked_tools:
                item["blocked_tools"] = blocked_tools
            hints = self.mcp_engine.get_server_hints(server_name)
            if hints:
                item["hints"] = hints
            indexed_servers.append(yaml.dump(item, sort_keys=False).strip())

        additional_msg = "\n###\n".join(indexed_servers) if indexed_servers else "No indexed servers available."
        self.indexed_servers = [payload.get("server_name") for payload in servers if payload.get("server_name")]
        if indexed_tool_counts:
            self.mcp_engine.usage_tracker.set_indexed_tools(indexed_tool_counts)

        self.define_semantic_router(mcp, additional_msg)
        yield

    def register_tools(self):
        self.execute_tool = ExecuteToolTool(self.mcp_engine)
        self.search_tools = SearchTools(self.mcp_engine)
        self.get_server_info = GetServerInfoTool(self.mcp_engine)
        self.list_server_tools = ListServerToolsTool(self.mcp_engine)
        self.get_tool_details = GetToolDetailsTool(self.mcp_engine)
        self.manage_server = ManageServerTool(self.mcp_engine)
        self.list_running_servers = ListRunningServersTool(self.mcp_engine)
        self.poll_task_result = PollTaskResultTool(self.mcp_engine)
        self.get_content = GetContentTool(self.mcp_engine.content_manager)

    def define_semantic_router(self, mcp: FastMCP, additional_msg: str):
        @mcp.tool(
            name="semantic_router",
            description=f"""
            Single entry point for all your MCP servers. One tool, one call signature.

            OPERATIONS & PARAMETERS:
            - search_tools         query (required), limit, scope, target_servers, enhanced
            - get_server_info      server_name (required)
            - list_server_tools    server_name (required), limit, offset
            - get_tool_details     server_name, tool_name (both required)
            - manage_server        server_name, action ('start' | 'shutdown') (both required)
            - list_running_servers none
            - execute_tool         server_name, tool_name (required), arguments, timeout, in_background, priority
            - poll_task_result     task_id (required)
            - get_content          ref_id (required), chunk_index (optional)

            WORKFLOW:
            1. search_tools(query) to find the tool.
            2. get_tool_details(server_name, tool_name) to read the input schema.
            3. execute_tool(..., arguments) to run it. The server is started automatically if
               it is stopped, so manage_server('start') is optional (only use it to pre-warm).
            4. Large outputs are offloaded: the reply contains ref_id, total_chunks and the exact
               get_content(ref_id, chunk_index) calls to fetch each part.
            5. Long running tools: execute_tool(..., in_background=true) then poll_task_result(task_id).

            NOTES:
            - Only 'tool' scope is supported: 'prompt' and 'resource' scopes are not indexed.
            - enhanced=false by default (fast, keeps technical terms). Use enhanced=true only for vague queries.
            - Every reply reports server state (stopped/starting/running/failed), blocked tools and
              ignored servers, plus the exact cause when something fails.

            ACCESS CONTROL:
            - Ignored servers do not appear in search results; their operations return an explicit error.
            - Blocked tools are flagged in search/list results and cannot be executed.

            -----------------------
            LIST OF INDEXED SERVERS
            -----------------------
            {additional_msg}
            """,
        )
        async def semantic_router(
            operation: Annotated[
                Literal[
                    "search_tools",
                    "get_server_info",
                    "list_server_tools",
                    "get_tool_details",
                    "manage_server",
                    "list_running_servers",
                    "execute_tool",
                    "poll_task_result",
                    "get_content",
                ],
                "The operation to perform in the MCP ecosystem",
            ],
            # search parameters
            query: Annotated[Optional[str], "Natural language search query (be specific in terms of technical features) for finding servers or tools"] = None,
            limit: Annotated[Optional[int], "Maximum number of results to return (default: 10 for search, 50 for list_server_tools)"] = None,
            scope: Annotated[List[str], "Filter results by type. Only 'tool' is supported right now."] = ["tool"],
            enhanced: Annotated[bool, "Use LLM query enhancement. Default false: faster and preserves technical terms. Set true for vague queries."] = False,
            # Server/tool identification parameters
            server_name: Annotated[Optional[str], "Name of the MCP server to operate on"] = None,
            target_servers: Annotated[Optional[List[str]], "List of server names to filter tool search results"] = None,
            tool_name: Annotated[Optional[str], "Name of the tool to retrieve details or execute"] = None,
            # Pagination parameters
            offset: Annotated[Optional[str], "Pagination cursor for retrieving next page of results"] = None,
            # Server management parameters
            action: Annotated[Literal["start", "shutdown"], "Server lifecycle action: 'start' to launch, 'shutdown' to terminate"] = "start",
            # Tool execution parameters
            arguments: Annotated[Optional[dict], "Tool-specific arguments as a dictionary matching the tool's schema"] = None,
            timeout: Annotated[float, "Maximum execution time in seconds (default: 60)"] = 60.0,
            in_background: Annotated[bool, "Execute tool asynchronously and return task ID immediately (default: False)"] = False,
            priority: Annotated[int, "Background task priority, lower numbers run first (default: 1)"] = 1,
            # Background task parameters
            task_id: Annotated[Optional[str], "Task identifier for polling background execution status"] = None,
            # Content retrieval parameters
            ref_id: Annotated[Optional[str], "Reference ID for retrieving offloaded content"] = None,
            chunk_index: Annotated[Optional[int], "Specific chunk index to retrieve (for large text content)"] = None,
        ) -> ToolResult:
            self.mcp_engine.usage_tracker.record_request(operation)
            try:
                match operation:
                    case "search_tools":
                        if not query:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'query' is required for search_tools")]
                            )

                        server_names = self.indexed_servers
                        if target_servers:
                            server_names = target_servers

                        ignored_overlap = sorted(set(server_names).intersection(set(self.ignore_servers or [])))
                        if ignored_overlap:
                            return ToolResult(
                                content=[TextContent(type="text", text=f"Error: Some servers in 'target_servers' are set to be ignored: {ignored_overlap}")]
                            )

                        if not server_names:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: No indexed servers available for search")]
                            )

                        return await self.search_tools(
                            query=query,
                            limit=limit if limit is not None else 10,
                            scope=scope,
                            server_names=server_names,
                            enhanced=bool(enhanced),
                        )

                    case "get_server_info":
                        if server_name is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'server_name' is required for get_server_info")]
                            )
                        return await self.get_server_info(server_name=server_name)

                    case "list_server_tools":
                        if server_name is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'server_name' is required for list_server_tools")]
                            )
                        return await self.list_server_tools(
                            server_name=server_name,
                            limit=limit if limit is not None else 50,
                            offset=offset,
                        )

                    case "get_tool_details":
                        if server_name is None or tool_name is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'server_name' and 'tool_name' are required for get_tool_details")]
                            )
                        return await self.get_tool_details(
                            tool_name=tool_name,
                            server_name=server_name,
                        )

                    case "manage_server":
                        if server_name is None or action is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'server_name' and 'action' are required for manage_server")]
                            )
                        return await self.manage_server(
                            server_name=server_name,
                            action=action,
                        )

                    case "list_running_servers":
                        return await self.list_running_servers()

                    case "execute_tool":
                        if server_name is None or tool_name is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'server_name' and 'tool_name' are required for execute_tool")]
                            )
                        return await self.execute_tool(
                            server_name=server_name,
                            tool_name=tool_name,
                            arguments=arguments,
                            timeout=timeout or 60.0,
                            in_background=bool(in_background),
                            priority=priority if priority is not None else 1,
                        )

                    case "poll_task_result":
                        if task_id is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'task_id' is required for poll_task_result")]
                            )
                        return await self.poll_task_result(task_id=task_id)

                    case "get_content":
                        if ref_id is None:
                            return ToolResult(
                                content=[TextContent(type="text", text="Error: 'ref_id' is required for get_content")]
                            )
                        return await self.get_content(ref_id=ref_id, chunk_index=chunk_index)

                    case _:
                        return ToolResult(
                            content=[TextContent(type="text", text=f"Unknown operation: {operation}")]
                        )

            except Exception as e:
                logger.error(f"semantic_router error on operation '{operation}': {e}")
                return ToolResult(
                    content=[TextContent(type="text", text=f"Router failed: {str(e)}")]
                )
