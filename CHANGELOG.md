# Changelog

Tutte le modifiche rilevanti a **OmniMCP Engine** (`marcoand75/omnimcp-engine`), mantenuto come motore vendored per [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio) e derivato da [milkymap/omnimcp](https://github.com/milkymap/omnimcp).
All notable changes to **OmniMCP Engine** (`marcoand75/omnimcp-engine`), maintained as the vendored engine for [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio) and derived from [milkymap/omnimcp](https://github.com/milkymap/omnimcp).

## [Unreleased]

### Aggiunto / Added

### Modificato / Changed

### Corretto / Fixed

## [0.3.1] - 2026-12-31

### Aggiunto / Added
- **Documentazione bilingue (`docs/`, `docs/en/`, `README.it.md`)**: guide complete su architettura, configurazione, operazioni HTTP (`/health`, `/stats`, `--skip-index`), sicurezza e flusso di rilascio.
  - *EN:* **Bilingual documentation (`docs/`, `docs/en/`, `README.it.md`)**: complete guides for architecture, configuration, HTTP operations (`/health`, `/stats`, `--skip-index`), security, and releases.
- **Avvisi di terze parti (`THIRD-PARTY-NOTICES.txt`)**: inventario completo delle dipendenze Python di runtime/test e delle relative licenze open source.
  - *EN:* **Third-party notices (`THIRD-PARTY-NOTICES.txt`)**: complete inventory of runtime/dev Python dependencies and their open-source licenses.

### Modificato / Changed
- **`.env.example`**: aggiunte tutte le variabili v0.3+ (`OMNIMCP_AUTH_TOKEN`, `SKIP_INDEX_ON_SERVE`, `INDEX_RETRY_COOLDOWN_SECONDS`, `LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `USAGE_STATS_PATH`, `INDEX_CACHE_PATH`, `INDEX_NAME`, `MCP_TOOL_AUTOSTART`, `MCP_SERVER_MAX_LOOP_ERRORS`, override per servizio).
  - *EN:* **`.env.example`**: documented all v0.3+ variables (`OMNIMCP_AUTH_TOKEN`, `SKIP_INDEX_ON_SERVE`, `INDEX_RETRY_COOLDOWN_SECONDS`, `LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `USAGE_STATS_PATH`, `INDEX_CACHE_PATH`, `INDEX_NAME`, `MCP_TOOL_AUTOSTART`, `MCP_SERVER_MAX_LOOP_ERRORS`, per-service overrides).
- **Sito progetto (`site/`) e `README.md`**: aggiornamento a `SITE_STANDARD.md` v2.1, correzione conteggi (`31` test pytest, `OmniMCP-Studio v1.2.1`), rimozione riferimenti obsoleti e crediti autore/upstream visibili.
  - *EN:* **Project site (`site/`) and `README.md`**: upgraded to `SITE_STANDARD.md` v2.1, corrected counts (`31` pytest tests, `OmniMCP-Studio v1.2.1`), cleaned stale references, and highlighted author/upstream credits.

### Corretto / Fixed
- **Fallback versione in `mcp_server.py`**: allineato il fallback versione in `_stats_snapshot()` da `"0.2.1"` a `"0.3.1"` quando i metadati del pacchetto non sono disponibili.
  - *EN:* **Version fallback in `mcp_server.py`**: updated `_stats_snapshot()` version fallback from `"0.2.1"` to `"0.3.1"` when package metadata is unavailable.

## [0.3.0] - 2026-12-31

### Aggiunto / Added
- **Cache persistente degli schemi e delle descrizioni (`services/index_cache.py`)**: firma SHA-256 per singolo tool e per server (`index_cache.json`), salto automatico delle descrizioni LLM invariate e cooldown sui fallimenti (`INDEX_RETRY_COOLDOWN_SECONDS=3600`).
  - *EN:* **Persistent schema & description cache (`services/index_cache.py`)**: per-tool and per-server SHA-256 signatures (`index_cache.json`), automatic skip of unchanged LLM descriptions, and failure cooldown (`INDEX_RETRY_COOLDOWN_SECONDS=3600`).
- **Avvio rapido con `--skip-index` (`__init__.py`, `settings.py`)**: nuova opzione CLI `--skip-index` e variabile `SKIP_INDEX_ON_SERVE` per avviare `omnimcp serve` riutilizzando subito l'indice Qdrant esistente.
  - *EN:* **Fast startup via `--skip-index` (`__init__.py`, `settings.py`)**: new CLI flag `--skip-index` and `SKIP_INDEX_ON_SERVE` env var to start `omnimcp serve` directly against the existing Qdrant index.
- **Statistiche persistenti (`services/usage.py`)**: `UsageTracker` atomico (`usage_stats.json`) per richieste, ricerche semantiche, chiamate/errori/latenza media per ogni server MCP e per ogni tool, serie oraria 24h e ultimi 20 errori.
  - *EN:* **Persistent usage tracking (`services/usage.py`)**: atomic `UsageTracker` (`usage_stats.json`) for requests, semantic searches, per-server/per-tool calls/errors/average latency, 24h hourly series, and last 20 errors.
- **Endpoint HTTP `GET /health` e `GET /stats`** (`mcp_server.py`): monitoraggio live senza accedere al lock esclusivo di Qdrant.
  - *EN:* **HTTP `GET /health` and `GET /stats` endpoints** (`mcp_server.py`): live monitoring without touching Qdrant's exclusive file lock.
- **Autenticazione HTTP opzionale (`OMNIMCP_AUTH_TOKEN`)**: middleware `Bearer` / `X-API-Key` per proteggere `/mcp` e `/stats` su reti LAN (lasciando pubblico `/health`).
  - *EN:* **Optional HTTP auth (`OMNIMCP_AUTH_TOKEN`)**: `Bearer` / `X-API-Key` middleware protecting `/mcp` and `/stats` on LAN networks (leaving `/health` public).
- **Resilienza chiamate LLM (`settings.py`, `services/descriptor.py`)**: nuovi parametri `LLM_REQUEST_TIMEOUT_SECONDS=30` e `LLM_MAX_RETRIES=1`, più cache in memoria del supporto `json_object` per evitare chiamate ripetute in errore.
  - *EN:* **LLM call resilience (`settings.py`, `services/descriptor.py`)**: added `LLM_REQUEST_TIMEOUT_SECONDS=30` and `LLM_MAX_RETRIES=1`, plus cached `_json_object_supported` detection to avoid repeated failing calls.
- **Governance & Community**: aggiunti `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, template Issue/PR e `dependabot.yml`.
  - *EN:* **Governance & Community**: added `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, Issue/PR templates, and `dependabot.yml`.
- **Test** (`tests/test_usage_and_http.py`, `tests/test_index_cache.py`, `tests/test_engine_and_tools.py`): copertura per `UsageTracker`, `IndexCache`, `/health`, `/stats`, autenticazione opzionale e regressione `CancelledError` (**31 test totali**).
  - *EN:* **Tests** (`tests/test_usage_and_http.py`, `tests/test_index_cache.py`, `tests/test_engine_and_tools.py`): coverage for `UsageTracker`, `IndexCache`, `/health`, `/stats`, optional auth, and `CancelledError` regression (**31 total tests**).

### Corretto / Fixed
- **Crash `CancelledError` durante l'indicizzazione (`mcp_engine.py`, `utilities.py`)**: corretto il controllo `asyncio.gather(..., return_exceptions=True)` da `Exception` a `BaseException` (Python 3.12+) e incapsulato `CancelledError` in `RuntimeError` dentro `retrieve_mcp_server_tool`.
  - *EN:* **`CancelledError` crash during indexing (`mcp_engine.py`, `utilities.py`)**: fixed `asyncio.gather(..., return_exceptions=True)` checks from `Exception` to `BaseException` (Python 3.12+) and wrapped `CancelledError` into `RuntimeError` in `retrieve_mcp_server_tool`.
- **Timeout di sicurezza ZMQ (`mcp_engine.py`)**: `handle_tool_call` applica un timeout di sicurezza (`timeout + 15s`) su `recv_multipart()` per evitare blocchi infiniti.
  - *EN:* **ZMQ safety timeout (`mcp_engine.py`)**: `handle_tool_call` enforces a safety timeout (`timeout + 15s`) on `recv_multipart()` to avoid indefinite hangs.
- **Rilevamento `isError=True` (`mcp_engine.py`)**: errori logici restituiti dai tool MCP vengono registrati correttamente nelle statistiche e nei log.
  - *EN:* **`isError=True` detection (`mcp_engine.py`)**: MCP tool-level errors are accurately tracked in usage stats and logs.
- **Pulizia `list_running_servers()` (`mcp_engine.py`)**: esclude eventuali task già terminati.
  - *EN:* **`list_running_servers()` cleanup (`mcp_engine.py`)**: excludes already finished tasks.
- **Workflow GitHub Pages (`pages.yml`)**: corretto `type:` -> `types:` nel trigger `pull_request`.
  - *EN:* **GitHub Pages workflow (`pages.yml`)**: fixed `type:` -> `types:` in `pull_request` trigger.

## [0.2.1] - 2026-12-11

### Cambiato / Changed
- **Uniformità nome repository (`marcoand75/omnimcp-engine`)**: rinominato il repository GitHub da `marcoand75/omnimcp` a `marcoand75/omnimcp-engine` e aggiornati tutti i link in `pyproject.toml`, `README.md`, sito GitHub Pages (`https://marcoand75.github.io/omnimcp-engine/`) e metadati SEO.
  - *EN:* **Repository rename (`marcoand75/omnimcp-engine`)**: renamed the GitHub repository from `marcoand75/omnimcp` to `marcoand75/omnimcp-engine` and updated all references in `pyproject.toml`, `README.md`, GitHub Pages (`https://marcoand75.github.io/omnimcp-engine/`), and SEO metadata.

## [0.2.0] - 2026-12-11

### Aggiunto / Added
- **Compatibilità multi-provider OpenAI (`settings.py`, `services/`)**: supporto a `OPENAI_BASE_URL`, override per singolo servizio (`EMBEDDING_*`, `DESCRIPTOR_*`, `VISION_*`), chiave opzionale per endpoint locali senza autenticazione, fallback JSON (`DESCRIPTOR_STRUCTURED_OUTPUT=false`) con supporto `reasoning_content`, `EMBEDDING_SEND_DIMENSIONS`, e `input_type` asimmetrici (`EMBEDDING_QUERY_INPUT_TYPE` / `EMBEDDING_DOCUMENT_INPUT_TYPE`).
  - *EN:* **Multi-provider OpenAI compatibility**: `OPENAI_BASE_URL`, per-service API key/base URL overrides, optional API key for unauthenticated local servers, JSON fallback (`DESCRIPTOR_STRUCTURED_OUTPUT=false`) with `reasoning_content` handling, `EMBEDDING_SEND_DIMENSIONS`, and asymmetric `input_type` support.
- **Gestione segreti & dotenv (`__init__.py`, `utilities.py`)**: supporto a `OMNIMCP_ENV_FILE`, `MCP_ENV_FILE` ed espansione dei segreti `{env:VAR}` in `mcp-servers.json`.
  - *EN:* **Secrets & dotenv support**: added `OMNIMCP_ENV_FILE`, `MCP_ENV_FILE`, and `{env:VAR}` placeholder expansion in `mcp-servers.json`.
- **Ciclo di vita & Auto-start (`mcp_engine.py`)**: stati espliciti (`stopped`/`starting`/`running`/`failed`), `MCP_TOOL_AUTOSTART=true`, backoff su errori transitori fino a `MCP_SERVER_MAX_LOOP_ERRORS`, lock concorrente per singolo server (`_server_start_locks`) e tracciamento atomico dei task accodati (`queued_tasks`).
  - *EN:* **Lifecycle & Auto-start**: explicit server states, `MCP_TOOL_AUTOSTART=true`, exponential backoff for transient errors up to `MCP_SERVER_MAX_LOOP_ERRORS`, per-server startup lock, and atomic `queued_tasks` background tracking.
- **CLI & Logging (`__init__.py`, `log.py`)**: opzione `--version`, opzioni Click unificate, errori configurazione leggibili tramite `ClickException`, `ColorFormatter` allineato con supporto `NO_COLOR`, e banner di avvio su `stderr`.
  - *EN:* **CLI & Logging**: `--version` flag, deduplicated Click options, clean `ClickException` config errors, aligned `ColorFormatter` with `NO_COLOR`, and `stderr`-only startup banner.
- **Suite di test (`tests/`)**: 26 test automatizzati `pytest` (settings, config UTF-8, `ContentManager`, `DescriptorService`, `EmbeddingService`, `IndexService` `:memory:`, `MCPEngine`, tool wrapper e CLI).
  - *EN:* **Test suite (`tests/`)**: 26 automated `pytest` tests covering settings, UTF-8 config, `ContentManager`, `DescriptorService`, `EmbeddingService`, in-memory `IndexService`, `MCPEngine`, tool wrappers, and CLI.
- **Documentazione, SVG & Sito progetto (`README.md`, `assets/`, `site/`, `NOTICE.md`)**: diagrammi SVG nativi, documentazione completa delle variabili d'ambiente e sito statico bilingue IT/EN conforme a `SITE_STANDARD.md` v2.0 con collegamenti a [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio).
  - *EN:* **Docs, SVGs & Project Site**: native SVG architecture diagrams, complete environment variable docs, and bilingual IT/EN static site following `SITE_STANDARD.md` v2.0 with links to [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio).

### Corretto / Fixed
- **Windows asyncio (`__init__.py`)**: `WindowsSelectorEventLoopPolicy()` impostata prima di `asyncio.run` per eliminare il `RuntimeWarning` di `pyzmq` su Windows.
- **Paginazione & Schema (`mcp_server.py`, `tools/`, `utilities.py`, `services/index.py`)**: corretta la paginazione in `ListServerToolsTool` (`limit`/`offset`), aggiunta paginazione `nextCursor` in `list_all_tools`, rimosso `enhanced=True` errato quando `None`, risolti i literal `\\n` in `PollTaskResultTool`, e resa multi-pagina la cancellazione `delete_server` in Qdrant.
- **Sicurezza & UTF-8 (`content_manager.py`, `utilities.py`)**: encoding `utf-8` esplicito su Windows e validazione anti path-traversal su `ref_id`.
- **Chiusura risorse (`descriptor.py`, `embedding.py`, `mcp_engine.py`, `utilities.py`)**: chiusura pulita di `AsyncOpenAI` in `__aexit__`, rimossa doppia chiusura `AsyncExitStack`, e preservazione dell'errore primario in `retrieve_mcp_server_tool`.

## [0.1.1] - 2025
- Baseline upstream da [milkymap/omnimcp](https://github.com/milkymap/omnimcp).
