# Router API & HTTP Endpoints

[Versione italiana](../API.md)

## 1. MCP Meta-Tool (`semantic_router`)

OmniMCP Engine exposes a single MCP tool named `semantic_router`, keeping initial tool definition overhead to ~500 tokens.

| Operation | Main Parameters | Purpose |
|---|---|---|
| `search_tools` | `query` (req.), `limit`, `scope`, `target_servers`, `enhanced` | Semantic tool lookup in Qdrant. Defaults to `enhanced=false`. |
| `get_server_info` | `server_name` (req.) | Returns metadata, description, and limitations for the specified server. |
| `list_server_tools` | `server_name` (req.), `limit`, `offset` | Paginates registered tools for a specific MCP server. |
| `get_tool_details` | `server_name`, `tool_name` (req.) | Loads the full JSON schema for a single tool right before execution. |
| `manage_server` | `server_name`, `action` (`start` \| `shutdown`) | Manually starts or shuts down a configured MCP server. |
| `list_running_servers` | none | Lists currently running MCP servers and runtime status. |
| `execute_tool` | `server_name`, `tool_name`, `arguments`, `timeout`, `in_background`, `priority` | Calls an upstream MCP tool (auto-starting when `MCP_TOOL_AUTOSTART=true`) or queues background execution. |
| `poll_task_result` | `task_id` (req.) | Polls execution state or retrieves the output of a background task. |
| `get_content` | `ref_id` (req.), `chunk_index` | Retrieves chunked results stored under `TOOL_OFFLOADED_DATA_PATH` via `ref_id`. |

## 2. HTTP Endpoints (`TRANSPORT=http`)

When serving HTTP (`http://<HOST>:<PORT>/mcp`), two Qdrant-lock-free monitoring routes are exposed:

- `GET /health`: always public; reports process readiness, uptime, and engine version.
- `GET /stats`: protected when `OMNIMCP_AUTH_TOKEN` is set; returns persistent `UsageTracker` totals, per-server/per-tool stats, 24h hourly series, and recent errors.

## 3. Optional HTTP Auth (`OMNIMCP_AUTH_TOKEN`)

When `OMNIMCP_AUTH_TOKEN` is configured:
- `GET /health` remains unauthenticated for liveness/readiness checks.
- Requests to `/mcp` and `/stats` require either:
  - `Authorization: Bearer <token>`
  - `X-API-Key: <token>`
- Missing or invalid credentials return `401 Unauthorized`.
