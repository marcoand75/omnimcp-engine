# OmniMCP Engine Configuration

[Versione italiana](../CONFIGURATION.md)

All runtime options are validated at startup by `ApiKeysSettings` (`src/omnimcp/settings.py`) and can be supplied via `.env`, `OMNIMCP_ENV_FILE`, process environment variables, or CLI flags. See also [`.env.example`](../.env.example).

## 1. Config & Secrets Files

- `CONFIG_PATH`: required path to the MCP server JSON definition file (`mcp-servers.json`). Supports `{env:VAR_NAME}` placeholders expanded at runtime.
- `OMNIMCP_ENV_FILE`: explicit path to OmniMCP's main `.env` file (used by desktop launchers such as OmniMCP-Studio).
- `MCP_ENV_FILE`: optional separate dotenv file dedicated to upstream MCP server API keys, loaded without overwriting pre-existing variables.
- `TOOL_OFFLOADED_DATA_PATH`: required directory storing large offloaded outputs, usage telemetry, and schema caches.

## 2. Qdrant Vector Store (pick one mode)

| Variable | Mode | Notes |
|---|---|---|
| `QDRANT_DATA_PATH=./qdrant_data` | Local disk storage | Recommended for single-process / Studio use. Do not combine with `QDRANT_URL`. |
| `QDRANT_DATA_PATH=:memory:` | In-memory | Ephemeral/testing only; no persistence. |
| `QDRANT_URL` (+ `QDRANT_API_KEY`) | Remote / Cloud Qdrant | Mutually exclusive with `QDRANT_DATA_PATH`. |
| `INDEX_NAME` | Collection name | Defaults to `omnimcp_idx`. |

## 3. AI Provider & Per-Service Overrides

- `OPENAI_API_KEY`: optional when targeting local unauthenticated OpenAI-compatible servers.
- `OPENAI_BASE_URL`: custom OpenAI-compatible base URL (empty = official OpenAI).
- Per-service overrides (fall back to primary values when unset):
  - `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`
  - `DESCRIPTOR_API_KEY`, `DESCRIPTOR_BASE_URL`
  - `VISION_API_KEY`, `VISION_BASE_URL`
- Models & vector size: `EMBEDDING_MODEL_NAME` (`text-embedding-3-small`), `DESCRIPTOR_MODEL_NAME` (`gpt-4.1-mini`), `VISION_MODEL_NAME` (`gpt-4.1-mini`), `DIMENSIONS` (`1024`).
- OpenAI-compatible endpoint quirks:
  - `DESCRIPTOR_STRUCTURED_OUTPUT` (`true`): set `false` when `json_schema` structured outputs are unsupported.
  - `EMBEDDING_SEND_DIMENSIONS` (`true`): set `false` for embedding models rejecting `dimensions` (e.g. NVIDIA NIM).
  - `EMBEDDING_QUERY_INPUT_TYPE` / `EMBEDDING_DOCUMENT_INPUT_TYPE`: asymmetric hints (e.g. `query` / `passage`).

## 4. Transport, Security, Cache & Resilience (v0.3+)

| Variable | Default | Description |
|---|---|---|
| `TRANSPORT` | `http` | Transport mode (`http` or `stdio`). |
| `HOST` / `PORT` | `localhost` / `8000` | HTTP bind address and port when `TRANSPORT=http`. |
| `OMNIMCP_AUTH_TOKEN` | empty | When set, protects `/mcp` and `/stats` requiring `Authorization: Bearer <token>` or `X-API-Key: <token>`. |
| `SKIP_INDEX_ON_SERVE` | `false` | Starts `serve` directly against existing Qdrant collections. |
| `INDEX_RETRY_COOLDOWN_SECONDS` | `3600` | Cooldown (seconds) before `serve` retries a failed server index (manual `index` ignores this). |
| `USAGE_STATS_PATH` | `<TOOL_OFFLOADED_DATA_PATH>/usage_stats.json` | Atomic usage statistics JSON file path. |
| `INDEX_CACHE_PATH` | `<TOOL_OFFLOADED_DATA_PATH>/index_cache.json` | SHA-256 tool schema cache JSON file path. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `30.0` | HTTP request timeout for descriptor LLM calls. |
| `LLM_MAX_RETRIES` | `1` | Maximum SDK retries for LLM calls (`0..10`). |
| `MCP_TOOL_AUTOSTART` | `true` | Automatically start target server on `execute_tool` when stopped. |
| `MCP_SERVER_MAX_LOOP_ERRORS` | `10` | Consecutive transient loop errors tolerated before shutdown. |
| `MAX_RESULT_TOKENS` | `5000` | Token threshold above which results are offloaded to disk. |
| `DESCRIBE_IMAGES` | `true` | Generate image captions using `VISION_MODEL_NAME`. |
