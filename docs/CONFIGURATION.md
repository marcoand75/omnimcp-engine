# Configurazione di OmniMCP Engine

[English version](en/CONFIGURATION.md)

Tutte le impostazioni sono validate all'avvio dal modello Pydantic `ApiKeysSettings` (`src/omnimcp/settings.py`) e possono provenire da file `.env`, da `OMNIMCP_ENV_FILE`, dall'ambiente di processo o da flag CLI. Consultare anche [`.env.example`](../.env.example).

## 1. File di configurazione e segreti

- `CONFIG_PATH`: percorso obbligatorio al file JSON dei server MCP (`mcp-servers.json`). Supporta segnaposti `{env:NOME_VARIABILE}` espansi a runtime.
- `OMNIMCP_ENV_FILE`: percorso esplicito del `.env` principale di OmniMCP (usato dai launcher desktop come OmniMCP-Studio).
- `MCP_ENV_FILE`: file dotenv opzionale dedicato alle API key dei server MCP upstream (es. GitHub, Brave, Tavily), caricato senza sovrascrivere variabili già definite.
- `TOOL_OFFLOADED_DATA_PATH`: directory obbligatoria dove vengono salvati output voluminosi, statistiche e cache di indicizzazione.

## 2. Qdrant (scegliere una sola modalità)

| Variabile | Modalità | Note |
|---|---|---|
| `QDRANT_DATA_PATH=./qdrant_data` | Storage locale su disco | Consigliata per uso singolo / Studio. Non impostare `QDRANT_URL`. |
| `QDRANT_DATA_PATH=:memory:` | In-memory | Solo test/demo effimeri; nessun dato persistito. |
| `QDRANT_URL` (+ `QDRANT_API_KEY`) | Server remoto / Cloud | Alternativa mutuamente esclusiva a `QDRANT_DATA_PATH`. |
| `INDEX_NAME` | Nome collezione Qdrant | Default `omnimcp_idx`. |

## 3. Provider AI e override per servizio

- `OPENAI_API_KEY`: facoltativa quando si usano endpoint locali OpenAI-compatibili privi di autenticazione.
- `OPENAI_BASE_URL`: URL base compatibile OpenAI (vuoto = OpenAI ufficiale).
- Override granulari (ereditano i valori principali se omessi):
  - `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`
  - `DESCRIPTOR_API_KEY`, `DESCRIPTOR_BASE_URL`
  - `VISION_API_KEY`, `VISION_BASE_URL`
- Modelli & dimensioni: `EMBEDDING_MODEL_NAME` (`text-embedding-3-small`), `DESCRIPTOR_MODEL_NAME` (`gpt-4.1-mini`), `VISION_MODEL_NAME` (`gpt-4.1-mini`), `DIMENSIONS` (`1024`).
- Adattatori endpoint compatibili:
  - `DESCRIPTOR_STRUCTURED_OUTPUT` (`true` default): impostare `false` se l'endpoint non supporta `json_schema`.
  - `EMBEDDING_SEND_DIMENSIONS` (`true` default): impostare `false` per modelli che rifiutano il campo `dimensions` (es. NVIDIA NIM).
  - `EMBEDDING_QUERY_INPUT_TYPE` / `EMBEDDING_DOCUMENT_INPUT_TYPE`: valori asimmetrici (es. `query` / `passage`).

## 4. Trasporto, sicurezza, cache e resilienza (v0.3+)

| Variabile | Default | Descrizione |
|---|---|---|
| `TRANSPORT` | `http` | Modalità trasporto (`http` o `stdio`). |
| `HOST` / `PORT` | `localhost` / `8000` | Interfaccia e porta HTTP quando `TRANSPORT=http`. |
| `OMNIMCP_AUTH_TOKEN` | vuota | Se valorizzata, protegge `/mcp` e `/stats` richiedendo `Authorization: Bearer <token>` o `X-API-Key: <token>`. |
| `SKIP_INDEX_ON_SERVE` | `false` | Avvia `serve` riusando l'indice Qdrant esistente se già popolato. |
| `INDEX_RETRY_COOLDOWN_SECONDS` | `3600` | Attesa (s) prima di ritentare durante `serve` un server fallito in indicizzazione (`index` manuale la ignora). |
| `USAGE_STATS_PATH` | `<TOOL_OFFLOADED_DATA_PATH>/usage_stats.json` | Percorso file statistiche d'uso atomiche. |
| `INDEX_CACHE_PATH` | `<TOOL_OFFLOADED_DATA_PATH>/index_cache.json` | Percorso cache hash SHA-256 degli schemi tool. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `30.0` | Timeout HTTP singolo per chiamate al descrittore LLM. |
| `LLM_MAX_RETRIES` | `1` | Numero massimo di retry SDK per chiamate LLM (`0..10`). |
| `MCP_TOOL_AUTOSTART` | `true` | Avvia automaticamente il server target su `execute_tool` se fermo. |
| `MCP_SERVER_MAX_LOOP_ERRORS` | `10` | Errori transitori consecutivi tollerati prima di arrestare il server. |
| `MAX_RESULT_TOKENS` | `5000` | Soglia oltre la quale l'output viene offloaded su file. |
| `DESCRIBE_IMAGES` | `true` | Descrive automaticamente le immagini tramite `VISION_MODEL_NAME`. |
