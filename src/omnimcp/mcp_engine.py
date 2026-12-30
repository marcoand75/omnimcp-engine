import asyncio
import json
import time
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from hashlib import sha256
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional, Self, Set, Tuple
from uuid import uuid4

import zmq
import zmq.asyncio as azmq
from mcp import ClientSession
from mcp.types import ListToolsResult

from .log import logger
from .services.content_manager import ContentManager
from .services.descriptor import DescriptorService
from .services.embedding import EmbeddingService
from .services.index import IndexService
from .services.index_cache import IndexCache, server_signature, tool_signature
from .services.usage import UsageTracker
from .settings import ApiKeysSettings
from .types import McpServerDescription, McpServersConfig, McpServerToolDescription, McpStartupConfig
from .utilities import list_all_tools, open_mcp_session, retrieve_mcp_server_tool


class MCPEngine:
    """Core orchestration engine for indexing, managing, and executing MCP servers/tools."""

    def __init__(self, api_keys_settings: ApiKeysSettings, mcp_config: McpServersConfig, mode: str = "serve"):
        self.api_keys_settings = api_keys_settings
        self.mcp_config = mcp_config
        self.mode = mode  # "index" or "serve"
        default_stats = Path(api_keys_settings.TOOL_OFFLOADED_DATA_PATH).resolve().parent / "usage_stats.json"
        stats_path = Path(api_keys_settings.USAGE_STATS_PATH) if api_keys_settings.USAGE_STATS_PATH else default_stats
        self.usage_tracker = UsageTracker(stats_path=stats_path)
        default_cache = Path(api_keys_settings.TOOL_OFFLOADED_DATA_PATH).resolve().parent / "index_cache.json"
        cache_path = Path(api_keys_settings.INDEX_CACHE_PATH) if api_keys_settings.INDEX_CACHE_PATH else default_cache
        self.index_cache = IndexCache(cache_path=cache_path)

    async def __aenter__(self) -> Self:
        self.resources_manager = AsyncExitStack()

        # Shared services (needed for both index and serve)
        index_service = IndexService(
            index_name=self.api_keys_settings.INDEX_NAME,
            dimensions=self.api_keys_settings.DIMENSIONS,
            qdrant_path=self.api_keys_settings.QDRANT_DATA_PATH,
            qdrant_url=self.api_keys_settings.QDRANT_URL,
            qdrant_api_key=self.api_keys_settings.QDRANT_API_KEY,
        )
        self.index_service = await self.resources_manager.enter_async_context(index_service)

        # Shared semaphores for indexing
        self.mcp_server_semaphore = asyncio.Semaphore(self.api_keys_settings.MCP_SERVER_INDEX_RATE_LIMIT)
        self.mcp_server_tool_semaphore = asyncio.Semaphore(self.api_keys_settings.MCP_SERVER_TOOL_INDEX_RATE_LIMIT)

        embedding_service = EmbeddingService(
            api_key=self.api_keys_settings.EMBEDDING_API_KEY or self.api_keys_settings.OPENAI_API_KEY,
            embedding_model_name=self.api_keys_settings.EMBEDDING_MODEL_NAME,
            dimension=self.api_keys_settings.DIMENSIONS,
            base_url=self.api_keys_settings.EMBEDDING_BASE_URL or self.api_keys_settings.OPENAI_BASE_URL,
            send_dimensions=self.api_keys_settings.EMBEDDING_SEND_DIMENSIONS,
        )
        descriptor_service = DescriptorService(
            openai_api_key=self.api_keys_settings.DESCRIPTOR_API_KEY or self.api_keys_settings.OPENAI_API_KEY,
            openai_model_name=self.api_keys_settings.DESCRIPTOR_MODEL_NAME,
            base_url=self.api_keys_settings.DESCRIPTOR_BASE_URL or self.api_keys_settings.OPENAI_BASE_URL,
            structured_output=self.api_keys_settings.DESCRIPTOR_STRUCTURED_OUTPUT,
            request_timeout=self.api_keys_settings.LLM_REQUEST_TIMEOUT_SECONDS,
            max_retries=self.api_keys_settings.LLM_MAX_RETRIES,
        )

        self.embedding_service = await self.resources_manager.enter_async_context(embedding_service)
        self.descriptor_service = await self.resources_manager.enter_async_context(descriptor_service)

        if self.mode == "serve":
            # Serve mode: additionally needs ZMQ, content manager, and background subscribers
            self.mcp_server_tasks: Dict[str, asyncio.Task] = {}
            # Complete registry of server tasks for clean shutdown even if a task finished early
            self._server_task_registry: Set[asyncio.Task] = set()
            self._server_start_locks: Dict[str, asyncio.Lock] = {}
            # Explicit server states: PENDING -> RUNNING | FAILED | STOPPED (never parsed from task name)
            self.mcp_server_states: Dict[str, str] = {}
            self.subscriber_tasks: Set[asyncio.Task] = set()
            self.queued_tasks: Set[str] = set()
            self.background_tasks: Dict[str, asyncio.Task] = {}

            self.ctx = azmq.Context()
            self.priority_queue = asyncio.PriorityQueue(maxsize=self.api_keys_settings.BACKGROUND_MCP_TOOL_QUEUE_SIZE)

            content_manager = ContentManager(
                storage_path=self.api_keys_settings.TOOL_OFFLOADED_DATA_PATH,
                openai_api_key=self.api_keys_settings.VISION_API_KEY or self.api_keys_settings.OPENAI_API_KEY,
                max_tokens=self.api_keys_settings.MAX_RESULT_TOKENS,
                describe_images=self.api_keys_settings.DESCRIBE_IMAGES,
                vision_model=self.api_keys_settings.VISION_MODEL_NAME,
                base_url=self.api_keys_settings.VISION_BASE_URL or self.api_keys_settings.OPENAI_BASE_URL,
            )
            self.content_manager = await self.resources_manager.enter_async_context(content_manager)

            for _ in range(self.api_keys_settings.BACKGROUND_MCP_TOOL_QUEUE_MAX_SUBSCRIBERS):
                task = asyncio.create_task(self.subscriber())
                self.subscriber_tasks.add(task)

        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            logger.error(
                f"Exception in MCPEngine context manager: {exc_value}",
                exc_info=(exc_type, exc_value, traceback),
            )

        if self.mode == "serve":
            cancelled_tasks: List[asyncio.Task] = []
            server_tasks = self._server_task_registry | set(self.mcp_server_tasks.values())
            for task in server_tasks:
                if not task.done():
                    task.cancel()
                    cancelled_tasks.append(task)
            if cancelled_tasks:
                logger.info(f"Cancelling {len(cancelled_tasks)} background MCP server task(s)")
                await asyncio.gather(*cancelled_tasks, return_exceptions=True)

            cancelled_tasks.clear()
            for task in self.subscriber_tasks:
                if not task.done():
                    task.cancel()
                    cancelled_tasks.append(task)
            if cancelled_tasks:
                logger.info(f"Cancelling {len(cancelled_tasks)} background tool subscriber(s)")
                await asyncio.gather(*cancelled_tasks, return_exceptions=True)

            cancelled_tasks.clear()
            for task_id, task in self.background_tasks.items():
                if not task.done():
                    logger.info(f"Cancelling background MCP tool task with ID: {task_id}")
                    task.cancel()
                    cancelled_tasks.append(task)
            if cancelled_tasks:
                await asyncio.gather(*cancelled_tasks, return_exceptions=True)

            self.ctx.term()

        self.usage_tracker.save(force=True)
        self.index_cache.save(force=True)
        await self.resources_manager.aclose()

    @asynccontextmanager
    async def create_socket(self, socket_type: int, socket_method: str, addr: str) -> AsyncGenerator[azmq.Socket, None]:
        if socket_method not in ["bind", "connect"]:
            raise ValueError(f"Invalid socket method: {socket_method}. Must be 'bind' or 'connect'.")

        socket = self.ctx.socket(socket_type)
        try:
            match socket_method:
                case "bind":
                    socket.bind(addr)
                case "connect":
                    socket.connect(addr)
            yield socket
        finally:
            socket.close(linger=0)
            logger.debug(f"Closed ZMQ socket ({socket_method}: {addr})")

    async def index_mcp_servers(self, *, respect_cooldown: bool = False) -> None:
        logger.info(f"Starting indexing of {len(self.mcp_config.mcpServers)} MCP servers")

        cooldown = self.api_keys_settings.INDEX_RETRY_COOLDOWN_SECONDS if respect_cooldown else 0
        tasks: List[asyncio.Task] = []
        server_tasks: List[Tuple[str, asyncio.Task]] = []
        for server_name, startup_config in self.mcp_config.mcpServers.items():
            if startup_config.ignore:
                logger.info(f"[{server_name}] Skipping (ignored)")
                continue

            server_info = await self.index_service.get_server(server_name=server_name)
            if server_info is not None and not startup_config.overwrite:
                logger.info(f"[{server_name}] Skipping (already indexed)")
                continue

            if respect_cooldown and not startup_config.overwrite:
                cooling, remaining = self.index_cache.in_failure_cooldown(server_name, cooldown)
                if cooling:
                    logger.info(f"[{server_name}] Skipping (recent failure cooldown, {int(remaining // 60)}m left; run 'index' to retry now)")
                    continue

            task = asyncio.create_task(
                self.protected_index_single_mcp_server(server_name, startup_config)
            )
            task.set_name(f"INDEX_TASK_{server_name}")
            tasks.append(task)
            server_tasks.append((server_name, task))

        if not tasks:
            logger.info("No servers to index")
            return

        results = await asyncio.gather(*tasks, return_exceptions=True)

        nb_success = 0
        nb_failures = 0
        total_tools = 0
        # server_name is tracked explicitly rather than parsed from task.get_name()
        for (server_name, _), result in zip(server_tasks, results):
            if isinstance(result, BaseException):
                logger.error(f"[{server_name}] Failed: {result}")
                self.index_cache.mark_server_failed(server_name, str(result))
                nb_failures += 1
            else:
                nb_success += 1
                total_tools += int(result)

        self.index_cache.save(force=True)
        logger.info(f"Indexing complete: {nb_success} servers, {total_tools} tools indexed, {nb_failures} failures")

        if nb_failures == len(tasks):
            # Allow serving if an existing index already contains non-ignored servers.
            existing_servers = await self.index_service.nb_servers(ignore_servers=self.list_servers_to_ignore())
            if existing_servers == 0:
                raise RuntimeError("All MCP server indexing attempts failed")
            logger.warning(
                f"All {nb_failures} new indexing attempts failed, but {existing_servers} servers are already indexed; continuing with the existing index."
            )

    async def protected_index_single_mcp_server(self, server_name: str, startup_config: McpStartupConfig) -> int:
        async with self.mcp_server_semaphore:
            return await self.index_single_mcp_server(server_name, startup_config)

    async def _describe_tool_limited(
        self,
        server_name: str,
        tool_name: str,
        tool_description: str,
        tool_schema: Dict[str, Any],
    ) -> tuple[McpServerToolDescription, bool]:
        model_name = self.api_keys_settings.DESCRIPTOR_MODEL_NAME
        sig = tool_signature(server_name, tool_name, tool_description, tool_schema, model_name=model_name)
        cached = self.index_cache.get_tool_description(sig)
        if cached is not None:
            try:
                return McpServerToolDescription(
                    title=cached["title"],
                    summary=cached["summary"],
                    utterances=cached.get("utterances") or [],
                ), True
            except Exception:
                pass

        async with self.mcp_server_tool_semaphore:
            desc = await self.descriptor_service.describe_mcp_server_tool(
                server_name=server_name,
                tool_name=tool_name,
                tool_description=tool_description,
                tool_schema=tool_schema,
            )
            self.index_cache.set_tool_description(sig, desc.model_dump())
            return desc, False

    async def index_single_mcp_server(self, server_name: str, startup_config: McpStartupConfig) -> int:
        logger.info(f"[{server_name}] Discovering tools...")

        tools: ListToolsResult = await retrieve_mcp_server_tool(
            server_name=server_name,
            mcp_startup_config=startup_config,
        )
        nb_tools = len(tools.tools)
        logger.info(f"[{server_name}] Found {nb_tools} tools")

        model_name = self.api_keys_settings.DESCRIPTOR_MODEL_NAME
        srv_hash = server_signature(tools.tools, model_name=model_name)
        if not startup_config.overwrite and self.index_cache.get_server_hash(server_name) == srv_hash:
            existing = await self.index_service.get_server(server_name=server_name)
            if existing is not None:
                logger.info(f"[{server_name}] Skipping (tool schemas unchanged)")
                return int(existing.get("nb_tools", nb_tools))

        logger.info(f"[{server_name}] Generating tool descriptions...")
        tasks = [
            self._describe_tool_limited(
                server_name=server_name,
                tool_name=tool.name,
                tool_description=tool.description or "",
                tool_schema=tool.inputSchema,
            )
            for tool in tools.tools
        ]

        enhanced_results = await asyncio.gather(*tasks, return_exceptions=True)
        described_tools: List[McpServerToolDescription] = []
        cache_hits = 0
        for i, res in enumerate(enhanced_results):
            if isinstance(res, BaseException):
                logger.error(f"[{server_name}] Error describing tool '{tools.tools[i].name}': {res}")
                raise RuntimeError(f"Failed to describe all tools from server '{server_name}'") from res
            desc, from_cache = res
            described_tools.append(desc)
            if from_cache:
                cache_hits += 1
        logger.info(f"[{server_name}] Described {nb_tools} tools ({cache_hits} cached, {nb_tools - cache_hits} generated)")

        logger.info(f"[{server_name}] Generating server description...")
        server_description: McpServerDescription = await self.descriptor_service.describe_mcp_server(
            server_name=server_name,
            enhanced_tools=described_tools,
        )

        logger.info(f"[{server_name}] Creating embeddings...")
        texts: List[str] = [
            f"{server_description.title}\n"
            f"{server_description.summary}\n"
            f"Capabilities: {', '.join(server_description.capabilities)}\n"
            f"Limitations: {', '.join(server_description.limitations)}"
        ]
        for tool_desc in described_tools:
            texts.append(
                f"{tool_desc.title}\n"
                f"{tool_desc.summary}\n"
                f"Example Utterances: {', '.join(tool_desc.utterances)}"
            )

        embeddings = await self.embedding_service.create_embedding(
            texts=texts,
            input_type=self.api_keys_settings.EMBEDDING_DOCUMENT_INPUT_TYPE,
        )
        server_embedding, *tool_embeddings = embeddings
        enhanced_tool_embeddings = self.embedding_service.inject_base_into_corpus(
            base_embedding=server_embedding,
            corpus_embeddings=tool_embeddings,
            alpha=self.api_keys_settings.MCP_SERVER_EMBEDDING_WEIGHTS,
        )

        logger.info(f"[{server_name}] Indexing {nb_tools} tools...")
        await asyncio.gather(*[
            self.index_service.add_tool(
                server_name=server_name,
                tool_name=tool.name,
                tool_description=tool.description,
                tool_schema=tool.inputSchema,
                enhanced_tool=enhanced_tool,
                embedding=tool_embedding,
            )
            for tool, enhanced_tool, tool_embedding in zip(tools.tools, described_tools, enhanced_tool_embeddings)
        ])

        await self.index_service.add_server(
            server_name=server_name,
            mcp_server_description=server_description,
            embedding=server_embedding,
            nb_tools=nb_tools,
        )

        logger.info(f"[{server_name}] Done ({nb_tools} tools)")
        self.usage_tracker.set_indexed_tools({server_name: nb_tools})
        self.index_cache.mark_server_indexed(server_name, srv_hash, nb_tools)
        return nb_tools

    async def subscriber(self):
        logger.debug("Starting background MCP tool subscriber")
        while True:
            try:
                task = await self.priority_queue.get()
                try:
                    priority, (server_name, tool_name, arguments, timeout, task_id) = task
                    logger.info(
                        f"Processing background tool task {task_id} for tool '{tool_name}' on server '{server_name}' with priority {priority}"
                    )
                    task_handler = asyncio.create_task(
                        self.handle_tool_call(
                            server_name=server_name,
                            tool_name=tool_name,
                            arguments=arguments,
                            timeout=timeout,
                        )
                    )
                    self.background_tasks[task_id] = task_handler
                    self.queued_tasks.discard(task_id)
                    with suppress(Exception):
                        await task_handler
                    logger.info(f"Completed background tool task {task_id} for tool '{tool_name}' on server '{server_name}'")
                finally:
                    self.priority_queue.task_done()
            except asyncio.CancelledError:
                break

    async def call_mcp_tool(self, session: ClientSession, tool_name: str, tool_arguments: Dict, timeout: float = 60) -> bytes:
        try:
            async with asyncio.timeout(delay=timeout):
                result = await session.call_tool(name=tool_name, arguments=tool_arguments)
                content = []
                for content_block in result.content:
                    content_block_dict = content_block.model_dump()
                    content_block_dict.pop("annotations", None)
                    content_block_dict.pop("meta", None)
                    content.append(content_block_dict)
                is_error = bool(getattr(result, "isError", False))
                tool_call_result = json.dumps({
                    "status": not is_error,
                    "content": content,
                    "error_message": "Tool returned an error result" if is_error else None,
                }).encode("utf-8")
        except TimeoutError:
            logger.error(f"Timeout while executing tool '{tool_name}'")
            tool_call_result = json.dumps({"status": False, "error_message": "Tool execution timed out"}).encode("utf-8")
        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}': {e}")
            tool_call_result = json.dumps({"status": False, "error_message": str(e)}).encode("utf-8")

        return tool_call_result

    async def background_mcp_server(self, server_name: str, mcp_startup_config: McpStartupConfig, timeout: float = 50):
        async with AsyncExitStack() as resources_manager:
            session = await open_mcp_session(
                resources_manager=resources_manager,
                server_name=server_name,
                mcp_startup_config=mcp_startup_config,
                timeout=timeout,
            )
            tools_result = await list_all_tools(session)
            logger.info(f"[{server_name}] Ready with {len(tools_result.tools)} tools")

            current_task = asyncio.current_task()
            if current_task is not None:
                current_task.set_name(f"BACKGROUND_TASK_{server_name}_RUNNING")
            self._set_server_state(server_name, "RUNNING")

            server_hash = sha256(server_name.encode("utf-8")).hexdigest()
            router_socket = await resources_manager.enter_async_context(
                self.create_socket(zmq.ROUTER, "bind", f"inproc://{server_hash}")
            )

            poller = azmq.Poller()
            poller.register(router_socket, zmq.POLLIN)
            try:
                keep_loop = True
                consecutive_errors = 0
                max_consecutive_errors = self.api_keys_settings.MCP_SERVER_MAX_LOOP_ERRORS
                while keep_loop:
                    try:
                        hmap_socket_flag = dict(
                            await poller.poll(timeout=self.api_keys_settings.MCP_SERVER_POLLING_INTERVAL_MS)
                        )
                        if router_socket not in hmap_socket_flag:
                            continue
                        if hmap_socket_flag[router_socket] != zmq.POLLIN:
                            continue

                        caller_id, _, encoded_request = await router_socket.recv_multipart()
                        plain_request: Dict = json.loads(encoded_request.decode("utf-8"))
                        # A single failing tool call must not bring down the server:
                        # call_mcp_tool always returns a structured status/error_message payload.
                        tool_call_result = await self.call_mcp_tool(
                            session=session,
                            tool_name=plain_request.get("tool_name", ""),
                            tool_arguments=plain_request.get("tool_arguments", {}),
                            timeout=plain_request.get("timeout", 60),
                        )
                        await router_socket.send_multipart([caller_id, b"", tool_call_result])
                        consecutive_errors = 0
                    except asyncio.CancelledError:
                        logger.info(f"Background MCP server task cancelled for '{server_name}'")
                        keep_loop = False
                    except Exception as e:
                        consecutive_errors += 1
                        transient = isinstance(e, (ConnectionError, TimeoutError, OSError))
                        logger.error(
                            f"Error in background MCP server loop for '{server_name}' "
                            f"({'transient' if transient else 'persistent'}, "
                            f"{consecutive_errors}/{max_consecutive_errors}): {e}"
                        )
                        if not transient or consecutive_errors >= max_consecutive_errors:
                            self._set_server_state(server_name, "FAILED")
                            logger.error(f"Shutting down background MCP server '{server_name}' after {consecutive_errors} errors")
                            keep_loop = False
                        else:
                            await asyncio.sleep(min(2 ** consecutive_errors, 30))
            finally:
                with suppress(Exception):
                    poller.unregister(router_socket)
                logger.info(f"MCP server '{server_name}' has been shut down")

    def _set_server_state(self, server_name: str, state: str) -> None:
        """Set explicit internal state: PENDING | RUNNING | FAILED | STOPPED."""
        self.mcp_server_states[server_name] = state

    def get_server_state(self, server_name: str) -> str:
        """Observable server state: stopped | starting | running | failed | unknown."""
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            return "unknown"
        state = self.mcp_server_states.get(server_name)
        if state == "RUNNING":
            return "running"
        if state == "FAILED":
            return "failed"
        if state == "PENDING":
            return "starting"
        return "stopped"

    def server_states(self) -> dict:
        return {name: self.get_server_state(name) for name in self.mcp_config.mcpServers}

    def _clear_mcp_server_task(self, server_name: str, task: asyncio.Task) -> None:
        """Task completion callback: preserves explicit FAILED state, avoids task-name parsing."""
        if self.mcp_server_tasks.get(server_name) is not task:
            return
        self.mcp_server_tasks.pop(server_name, None)
        state = self.mcp_server_states.get(server_name)
        if task.cancelled():
            self._set_server_state(server_name, "STOPPED")
        elif task.exception() is not None or state == "FAILED":
            self._set_server_state(server_name, "FAILED")
        else:
            self._set_server_state(server_name, "STOPPED")
        logger.info(f"Cleared MCP server task for: {server_name}")

    async def start_mcp_server(self, server_name: str) -> Tuple[bool, Optional[str]]:
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            return False, f"Server '{server_name}' not found in config"

        lock = self._server_start_locks.setdefault(server_name, asyncio.Lock())
        async with lock:
            existing_task = self.mcp_server_tasks.get(server_name)
            if existing_task is not None and not existing_task.done() and self.get_server_state(server_name) == "running":
                return True, f"Server '{server_name}' already running"

            startup_config = self.mcp_config.mcpServers[server_name]
            task = asyncio.create_task(
                self.background_mcp_server(
                    server_name=server_name,
                    mcp_startup_config=startup_config,
                    timeout=startup_config.timeout,
                )
            )
            task.set_name(f"BACKGROUND_TASK_{server_name}_PENDING")

            self.mcp_server_tasks[server_name] = task
            self._server_task_registry.add(task)
            self._set_server_state(server_name, "PENDING")
            task.add_done_callback(lambda t, name=server_name: self._clear_mcp_server_task(name, t))

            while not task.done() and self.mcp_server_states.get(server_name) != "RUNNING":
                await asyncio.sleep(0.05)

            if self.mcp_server_states.get(server_name) == "RUNNING":
                logger.info(f"MCP server '{server_name}' is now running")
                return True, f"Successfully started server '{server_name}'"

            if task.cancelled():
                error = "Startup task was cancelled"
            else:
                exc = task.exception()
                error = str(exc) if exc is not None else "Unknown error"
            logger.error(f"MCP server task for '{server_name}' terminated during startup with error: {error}")
            return False, f"Failed to start MCP server '{server_name}': {error}"

    async def shutdown_mcp_server(self, server_name: str) -> Tuple[bool, Optional[str]]:
        task = self.mcp_server_tasks.get(server_name)
        if not task:
            logger.info(f"Server '{server_name}' not running")
            return True, f"Server '{server_name}' not running"

        try:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            logger.info(f"Successfully shutdown MCP server: {server_name}")
            return True, f"Successfully shutdown server '{server_name}'"
        except Exception as e:
            logger.error(f"Error shutting down server '{server_name}': {e}")
            return False, str(e)

    async def handle_tool_call(
        self,
        server_name: str,
        tool_name: str,
        arguments: Optional[dict] = None,
        timeout: float = 60,
    ) -> List[Dict[str, Any]]:
        started = time.monotonic()
        server_hash = sha256(server_name.encode("utf-8")).hexdigest()
        safety_timeout = max(float(timeout), 1.0) + 15.0
        try:
            async with self.create_socket(zmq.DEALER, "connect", f"inproc://{server_hash}") as socket:
                await socket.send_multipart([b""], flags=zmq.SNDMORE)
                await socket.send_json({
                    "tool_name": tool_name,
                    "tool_arguments": arguments or {},
                    "timeout": timeout,
                })
                _, encoded_response = await asyncio.wait_for(socket.recv_multipart(), timeout=safety_timeout)
                response: Dict[str, Any] = json.loads(encoded_response.decode("utf-8"))
                duration_ms = round((time.monotonic() - started) * 1000.0, 1)
                if response.get("status"):
                    self.usage_tracker.record_tool_call(server_name, tool_name, True, duration_ms)
                    logger.info(f"Tool call [{server_name}/{tool_name}] ok ({duration_ms:.0f}ms)")
                    return response["content"]
                error_message = response.get("error_message") or "Unknown error"
                self.usage_tracker.record_tool_call(server_name, tool_name, False, duration_ms, error=error_message)
                logger.warning(f"Tool call [{server_name}/{tool_name}] error ({duration_ms:.0f}ms): {error_message}")
                # If tool returned structured content alongside isError=True, surface it clearly
                if response.get("content"):
                    texts = [b.get("text", "") for b in response["content"] if isinstance(b, dict) and b.get("type") == "text"]
                    if texts:
                        error_message = " | ".join(t[:300] for t in texts if t)
                raise RuntimeError(f"Error executing tool '{tool_name}' on server '{server_name}': {error_message}")
        except TimeoutError as exc:
            duration_ms = round((time.monotonic() - started) * 1000.0, 1)
            msg = f"Timed out waiting for response from server '{server_name}' after {safety_timeout:.0f}s"
            self.usage_tracker.record_tool_call(server_name, tool_name, False, duration_ms, error=msg)
            logger.error(f"Tool call [{server_name}/{tool_name}] timeout ({duration_ms:.0f}ms)")
            raise RuntimeError(msg) from exc
        except RuntimeError:
            raise
        except Exception as exc:
            duration_ms = round((time.monotonic() - started) * 1000.0, 1)
            self.usage_tracker.record_tool_call(server_name, tool_name, False, duration_ms, error=str(exc))
            logger.error(f"Tool call [{server_name}/{tool_name}] failed ({duration_ms:.0f}ms): {exc}")
            raise

    async def execute_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments: Optional[dict] = None,
        timeout: float = 60,
        priority: int = 1,
        in_background: bool = False,
    ) -> List[Dict[str, Any]]:
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            raise ValueError(f"Server '{server_name}' not found in config: use search_tools to list available servers.")

        if self.is_server_ignored(server_name):
            raise PermissionError(
                f"Server '{server_name}' is ignored in the configuration and cannot be used. "
                "Remove 'ignore: true' from mcp-servers.json and re-index to enable it."
            )

        if self.is_tool_blocked(server_name, tool_name):
            raise PermissionError(
                f"Tool '{tool_name}' is blocked on server '{server_name}': "
                "remove it from 'blocked_tools' in mcp-servers.json to enable it."
            )

        state = self.get_server_state(server_name)
        if state != "running":
            if not self.api_keys_settings.MCP_TOOL_AUTOSTART:
                raise RuntimeError(
                    f"Server '{server_name}' is not running (state={state}). "
                    f"Call manage_server(server_name='{server_name}', action='start') before execute_tool."
                )
            logger.info(f"Auto-starting server '{server_name}' before executing '{tool_name}'")
            success, message = await self.start_mcp_server(server_name)
            if not success:
                raise RuntimeError(
                    f"Auto-start failed for server '{server_name}' (state={self.get_server_state(server_name)}): {message}. "
                    "Verify the server configuration in mcp-servers.json."
                )
            if self.get_server_state(server_name) != "running":
                raise RuntimeError(
                    f"Server '{server_name}' did not reach the running state (state={self.get_server_state(server_name)})."
                )

        if in_background:
            task_id = str(uuid4())
            self.queued_tasks.add(task_id)
            try:
                await self.priority_queue.put((priority, (server_name, tool_name, arguments, timeout, task_id)))
            except BaseException:
                self.queued_tasks.discard(task_id)
                raise
            logger.info(
                f"Queued tool '{tool_name}' on server '{server_name}' for background execution with priority {priority}"
            )
            return [
                {
                    "type": "text",
                    "text": f"Tool '{tool_name}' on server '{server_name}' has been queued for background execution with task ID {task_id}.",
                },
                {
                    "type": "text",
                    "text": f"Use task ID {task_id} with poll_task_result to check execution status and retrieve the result.",
                },
            ]

        result = await self.handle_tool_call(
            server_name=server_name,
            tool_name=tool_name,
            arguments=arguments,
            timeout=timeout,
        )
        return await self.content_manager.process_content(result)

    async def poll_task_result(self, task_id: str) -> Tuple[bool, Optional[List[Dict[str, Any]]], Optional[str]]:
        if task_id in self.queued_tasks and task_id not in self.background_tasks:
            return False, None, None

        task = self.background_tasks.get(task_id)
        if not task:
            return False, None, f"No background task found with ID {task_id}"

        if not task.done():
            return False, None, None

        try:
            result = task.result()
            del self.background_tasks[task_id]
            processed_result = await self.content_manager.process_content(result)
            return True, processed_result, None
        except Exception as e:
            del self.background_tasks[task_id]
            return False, None, str(e)

    def list_running_servers(self) -> list:
        return [name for name, task in self.mcp_server_tasks.items() if not task.done()]

    def qdrant_mode(self) -> str:
        if self.api_keys_settings.QDRANT_URL:
            return "remote"
        if self.api_keys_settings.QDRANT_DATA_PATH == ":memory:":
            return "memory"
        return "local"

    def list_servers_to_ignore(self) -> Optional[list]:
        if not self.mcp_config:
            return None

        ignored_servers = [
            server_name
            for server_name, startup_config in self.mcp_config.mcpServers.items()
            if startup_config.ignore
        ]
        return ignored_servers or None

    def get_server_hints(self, server_name: str) -> Optional[List[str]]:
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            return None

        return self.mcp_config.mcpServers[server_name].hints

    def is_tool_blocked(self, server_name: str, tool_name: str) -> bool:
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            return False

        blocked = self.mcp_config.mcpServers[server_name].blocked_tools
        return bool(blocked and tool_name in blocked)

    def is_server_ignored(self, server_name: str) -> bool:
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            return False

        return self.mcp_config.mcpServers[server_name].ignore

    def get_blocked_tools(self, server_name: str) -> Optional[List[str]]:
        if not self.mcp_config or server_name not in self.mcp_config.mcpServers:
            return None

        return self.mcp_config.mcpServers[server_name].blocked_tools
