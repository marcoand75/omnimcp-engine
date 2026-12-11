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
- **Documentation & tests** (`README.md`, `assets/*.svg`, `tests/`): added local SVG architecture diagrams, updated environment/configuration reference, and added an automated `pytest` test suite.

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
