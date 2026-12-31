# OmniMCP Engine Architecture

[Versione italiana](../ARCHITECTURE.md)

**OmniMCP Engine** (`omnimcp`) implements the **semantic meta-tool pattern**: rather than flooding an LLM context window with dozens of raw MCP tool schemas, it exposes a single `semantic_router` entry point backed by Qdrant vector retrieval, ZeroMQ worker routing, and local content offloading.

## 1. Core Modules (`src/omnimcp/`)

- `__init__.py`: Click CLI (`index`, `serve`, `--skip-index`, `--version`), layered dotenv loading (`OMNIMCP_ENV_FILE`, `.env`, `MCP_ENV_FILE`), and Windows `WindowsSelectorEventLoopPolicy` setup for `pyzmq`.
- `mcp_server.py`: `FastMCP` gateway exposing `semantic_router`, lock-free HTTP `GET /health` and `GET /stats` endpoints, and optional `OMNIMCP_AUTH_TOKEN` (`Bearer` / `X-API-Key`) auth protecting `/mcp` and `/stats`.
- `mcp_engine.py`: MCP server lifecycle orchestrator (`stopped`, `starting`, `running`, `failed`), per-server startup locks, `MCP_TOOL_AUTOSTART` on `execute_tool`, transient error backoff, ZeroMQ bridge workers, and `queued_tasks` tracking.
- `settings.py`: Pydantic v2 `ApiKeysSettings` validating mutually exclusive Qdrant modes, per-service provider overrides, and LLM timeout/retry knobs.
- `services/index.py` & `services/index_cache.py`: Qdrant indexing paired with SHA-256 schema caching (`index_cache.json`) and failure retry cooldowns (`INDEX_RETRY_COOLDOWN_SECONDS`).
- `services/descriptor.py` & `services/embedding.py`: bounded LLM descriptor calls (`LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`), structured-output JSON fallback, and asymmetric embedding handling.
- `services/content_manager.py`: local artifact offloading (`TOOL_OFFLOADED_DATA_PATH`) with `ref_id` path-traversal checks and progressive chunk/image inspection.
- `services/usage.py`: atomic `UsageTracker` (`usage_stats.json`) recording request totals, semantic searches, per-server/per-tool counts and average latency, 24h hourly buckets, and recent errors.
- `tools/`: internal handlers for the 9 router operations (`search_tools`, `get_server_info`, `list_server_tools`, `get_tool_details`, `manage_server`, `list_running_servers`, `execute_tool`, `poll_task_result`, `get_content`).

## 2. Data Flow

1. **Indexing (`omnimcp index` or `serve` startup)**:
   - Reads `CONFIG_PATH` and expands `{env:VAR}` placeholders using `MCP_ENV_FILE`.
   - Computes SHA-256 schema hashes via `IndexCache`.
   - Regenerates descriptions/embeddings only for changed tools, skipping unchanged servers and failed servers within cooldown.
2. **Serving (`omnimcp serve`)**:
   - Serves MCP requests over `http` (`/mcp`) or `stdio`.
   - `search_tools` performs semantic search in Qdrant and returns compact summaries.
   - `get_tool_details` fetches the full schema strictly on demand.
   - `execute_tool` auto-starts the target server if stopped (`MCP_TOOL_AUTOSTART`), dispatches over ZeroMQ with safety timeouts, and tracks `isError=True`.
   - Oversized responses above `MAX_RESULT_TOKENS` are offloaded to disk for slice reading via `get_content`.

## 3. OmniMCP-Studio Integration

`OmniMCP-Studio` vendors `src/omnimcp` under `vendor/omnimcp`, launches the isolated runtime (`omnimcp/.venv`), and polls HTTP `GET /health` and `GET /stats` without ever opening Qdrant's exclusive local file lock.
