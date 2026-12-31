# CLI Operations & Maintenance

[Versione italiana](../OPERATIONS.md)

## 1. Core CLI Commands

```bash
# Print installed package version
uv run omnimcp --version

# Full manual indexing (ignores prior failure cooldowns)
uv run omnimcp index --config-path ./mcp-servers.json

# Start HTTP gateway at http://localhost:8000/mcp
uv run omnimcp serve --config-path ./mcp-servers.json

# Fast startup skipping re-indexing when Qdrant already holds indexed servers
uv run omnimcp serve --config-path ./mcp-servers.json --skip-index
```

Diagnostic logs and the startup banner are emitted strictly on `stderr`, keeping `stdout` clean when running under `--transport stdio`.

## 2. Schema Cache (`index_cache.json`) & Fast Boot

- During indexing, OmniMCP computes SHA-256 signatures per tool/server against `index_cache.json`.
- Unchanged tools retain their existing vectors and descriptions without calling LLM or embedding endpoints again.
- If a server fails during `serve`, it enters a cooldown window (`INDEX_RETRY_COOLDOWN_SECONDS`); running `omnimcp index` explicitly bypasses that cooldown.

## 3. Automated Checks & Diagnostics

```bash
# Run full pytest suite (31 offline tests)
uv run --frozen pytest -v

# Check HTTP runtime health & live metrics without Qdrant lock contention
curl http://localhost:8000/health
curl http://localhost:8000/stats
```

## 4. Quick Troubleshooting

- **Qdrant local file lock on Windows**: when using local `QDRANT_DATA_PATH`, only one `omnimcp` process can hold the storage directory at a time. Query `GET /health` and `GET /stats` instead of opening Qdrant externally.
- **`401 Unauthorized` on `/mcp` or `/stats`**: check `OMNIMCP_AUTH_TOKEN` and send `Authorization: Bearer <token>` or `X-API-Key: <token>`.
- **Endpoints lacking structured JSON outputs**: set `DESCRIPTOR_STRUCTURED_OUTPUT=false` in `.env`.
