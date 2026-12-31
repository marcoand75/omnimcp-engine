# Architettura di OmniMCP Engine

[English version](en/ARCHITECTURE.md)

**OmniMCP Engine** (`omnimcp`) implementa il pattern **meta-tool semantico**: invece di esporre decine o centinaia di tool MCP direttamente nel contesto del modello LLM, espone l'unico entry point `semantic_router`, delegando ricerca, schema e carico utile a Qdrant, ZeroMQ e filesystem locale.

## 1. Componenti principali (`src/omnimcp/`)

- `__init__.py`: CLI Click (`index`, `serve`, `--skip-index`, `--version`), caricamento stratificato dotenv (`OMNIMCP_ENV_FILE`, `.env`, `MCP_ENV_FILE`), selezione `WindowsSelectorEventLoopPolicy` su Windows per evitare warning `pyzmq`.
- `mcp_server.py`: server `FastMCP` con unico tool `semantic_router`, endpoint HTTP `GET /health` e `GET /stats` privi di lock Qdrant, e middleware opzionale `OMNIMCP_AUTH_TOKEN` (`Bearer` / `X-API-Key`) su `/mcp` e `/stats`.
- `mcp_engine.py`: orchestratore del ciclo di vita dei server MCP (`stopped`, `starting`, `running`, `failed`), lock per singolo server (`_server_start_locks`), auto-start su `execute_tool` (`MCP_TOOL_AUTOSTART`), backoff errori transitori, worker ZeroMQ e tracciamento `queued_tasks`.
- `settings.py`: modello `ApiKeysSettings` (Pydantic v2) con validazione Qdrant mutuamente esclusiva, fallback chiave/URL per servizio e parametri di resilienza LLM.
- `services/index.py` & `services/index_cache.py`: indicizzazione vettoriale su Qdrant con controllo hash SHA-256 per singolo tool/server (`index_cache.json`) e cooldown di retry (`INDEX_RETRY_COOLDOWN_SECONDS`).
- `services/descriptor.py` & `services/embedding.py`: generazione descrizioni tool con timeout/retry controllati (`LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`), fallback JSON senza `structured_output` e gestione embedding asimmetrici.
- `services/content_manager.py`: offloading su disco (`TOOL_OFFLOADED_DATA_PATH`) con validazione anti path-traversal su `ref_id` e supporto chunk/descrizione immagini.
- `services/usage.py`: `UsageTracker` con scrittura atomica (`usage_stats.json`) per richieste, ricerche semantiche, latenza media per server/tool, serie oraria 24h e ultimi 20 errori.
- `tools/`: implementazioni interne delle 9 operazioni del router (`search_tools`, `get_server_info`, `list_server_tools`, `get_tool_details`, `manage_server`, `list_running_servers`, `execute_tool`, `poll_task_result`, `get_content`).

## 2. Flusso dati

1. **Indicizzazione (`omnimcp index` o startup di `serve`)**:
   - Legge `CONFIG_PATH` espandendo i segreti `{env:VAR}` da `MCP_ENV_FILE`.
   - Calcola le firme SHA-256 degli schemi tool tramite `IndexCache`.
   - Rigenera descrizioni ed embedding solo per tool nuovi o modificati; salta automaticamente i server invariati o in cooldown.
2. **Esecuzione (`omnimcp serve`)**:
   - Accetta richieste su `http` (`/mcp`) o `stdio`.
   - `search_tools` interroga Qdrant per intento semantico e restituisce riepiloghi leggeri.
   - `get_tool_details` carica lo schema completo solo per il tool scelto.
   - `execute_tool` avvia il server target se necessario (`MCP_TOOL_AUTOSTART`), invia la chiamata su ZeroMQ con timeout di sicurezza e rileva `isError=True`.
   - I payload superiori a `MAX_RESULT_TOKENS` vengono salvati su disco e letti progressivamente tramite `get_content`.

## 3. Integrazione in OmniMCP-Studio

`OmniMCP-Studio` incorpora il sorgente in `vendor/omnimcp/src/omnimcp`, gestisce il processo server in sottoprocesso isolato (`omnimcp/.venv`) e interroga `GET /health` e `GET /stats` in polling HTTP senza mai contendere il lock locale di Qdrant.
