# NOTICE

**OmniMCP** — Copyright (c) 2025 Ibrahima BA — MIT License
(see `LICENSE`).

This repository is a **modified snapshot** of
[OmniMCP](https://github.com/milkymap/omnimcp), maintained by
**Marco Andreacchio** ([marcoand75](https://github.com/marcoand75)).

## Modifiche rispetto all'upstream / Changes from upstream

- **Windows asyncio compatibility** (`src/omnimcp/__init__.py`): on Windows, `WindowsSelectorEventLoopPolicy()` is set before `asyncio.run(...)` in `index` and `serve`, eliminating the pyzmq `RuntimeWarning` caused by `ProactorEventLoop`.
- **OpenAI-compatible & multi-provider support** (`src/omnimcp/settings.py`, `src/omnimcp/services/`): added `OPENAI_BASE_URL`, per-service overrides (`EMBEDDING_*`, `DESCRIPTOR_*`, `VISION_*`), optional `OPENAI_API_KEY` for local unauthenticated servers, structured output JSON fallback (`DESCRIPTOR_STRUCTURED_OUTPUT`), `EMBEDDING_SEND_DIMENSIONS`, and asymmetric `EMBEDDING_QUERY_INPUT_TYPE` / `EMBEDDING_DOCUMENT_INPUT_TYPE`.
- **Environment & secrets handling** (`src/omnimcp/__init__.py`, `src/omnimcp/utilities.py`): added `OMNIMCP_ENV_FILE`, `MCP_ENV_FILE`, `{env:VAR}` placeholder expansion in `mcp-servers.json`, and UTF-8 file I/O across config and content storage.
- **Engine reliability & lifecycle** (`src/omnimcp/mcp_engine.py`, `src/omnimcp/utilities.py`, `src/omnimcp/services/index.py`): explicit server state tracking (`stopped`/`starting`/`running`/`failed`), per-server startup locking, `MCP_TOOL_AUTOSTART` on `execute_tool`, transient error backoff (`MCP_SERVER_MAX_LOOP_ERRORS`), queued background task status tracking, paginated MCP tool discovery (`nextCursor`), and multi-page Qdrant server deletion.
- **Gateway & tool fixes** (`src/omnimcp/mcp_server.py`, `src/omnimcp/tools/`, `src/omnimcp/services/content_manager.py`): `enhanced=false` default on `search_tools`, valid nullable JSON schemas, `ListServerToolsTool` pagination (`limit`, `offset`), safe `ref_id` path validation, consistent tool guidance, and clean stderr logging/startup banner.
- **Persistent usage stats, HTTP health/stats & optional auth (v0.3.0)** (`src/omnimcp/services/usage.py`, `src/omnimcp/mcp_server.py`, `src/omnimcp/settings.py`): atomic `UsageTracker` (`usage_stats.json`), Qdrant-lock-free `GET /health` and `GET /stats` endpoints, optional `OMNIMCP_AUTH_TOKEN` (`Bearer` / `X-API-Key`) middleware protecting `/mcp` and `/stats`.
- **Index schema cache & fast startup (v0.3.0)** (`src/omnimcp/services/index_cache.py`, `src/omnimcp/__init__.py`, `src/omnimcp/services/descriptor.py`): SHA-256 per-tool/per-server cache (`index_cache.json`) avoiding redundant LLM description calls, failure cooldown (`INDEX_RETRY_COOLDOWN_SECONDS`), `--skip-index` / `SKIP_INDEX_ON_SERVE`, LLM request timeout/retry controls, cached `_json_object_supported` detection, and Python 3.12 `CancelledError` (`BaseException`) resilience fixes.
- **Documentation, site & release alignment (v0.3.1)** (`THIRD-PARTY-NOTICES.txt`, `.env.example`, `README*.md`, `docs/`, `site/`, `mcp_server.py`): added complete third-party dependency notices, aligned the package version fallback (`0.3.1`), expanded `.env.example` with all v0.3 settings, created bilingual (`IT`/`EN`) technical documentation under `docs/`, and upgraded the project website (`site/`) to `SITE_STANDARD.md` v2.1 with explicit author and upstream attributions.
- **Documentation & tests** (`README.md`, `assets/*.svg`, `tests/`): added local SVG architecture diagrams, updated environment/configuration reference, and added an automated `pytest` test suite (**31 tests**).

## Compatibilità licenza / License compatibility

The upstream project is MIT-licensed; redistribution with modifications is allowed
provided that the original copyright notice and license are retained — both are
preserved in `LICENSE`. This file records the derivation and the changes, per the
MIT requirement to state significant modifications.

## Uso / Usage

Consumed as a vendored path dependency by
[OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio) (`vendor/omnimcp`).
Keep the two copies aligned: edit here, then copy `src/omnimcp` into the Studio
deployment folder.
