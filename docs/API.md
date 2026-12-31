# API Router & Endpoint HTTP

[English version](en/API.md)

## 1. Meta-Tool MCP (`semantic_router`)

OmniMCP Engine espone al client MCP un solo tool chiamato `semantic_router`, riducendo l'impronta iniziale delle definizioni a ~500 token.

| Operazione | Parametri principali | Scopo |
|---|---|---|
| `search_tools` | `query` (obbl.), `limit`, `scope`, `target_servers`, `enhanced` | Ricerca semantica dei tool su Qdrant. Default `enhanced=false`. |
| `get_server_info` | `server_name` (obbl.) | Restituisce metadati, descrizione e limiti del server MCP indicato. |
| `list_server_tools` | `server_name` (obbl.), `limit`, `offset` | Paginazione dei tool registrati per uno specifico server MCP. |
| `get_tool_details` | `server_name`, `tool_name` (obbl.) | Carica lo schema JSON completo di un tool solo prima della chiamata. |
| `manage_server` | `server_name`, `action` (`start` \| `shutdown`) | Avvia o arresta manualmente un server MCP configurato. |
| `list_running_servers` | nessuno | Elenca i server MCP attualmente avviati e il relativo stato runtime. |
| `execute_tool` | `server_name`, `tool_name`, `arguments`, `timeout`, `in_background`, `priority` | Esegue un tool su server MCP (con auto-start se `MCP_TOOL_AUTOSTART=true`) o lo accoda in background. |
| `poll_task_result` | `task_id` (obbl.) | Verifica lo stato o raccoglie il risultato finale di un task accodato. |
| `get_content` | `ref_id` (obbl.), `chunk_index` | Recupera porzioni/pagine di output salvati in `TOOL_OFFLOADED_DATA_PATH`. |

## 2. Endpoint HTTP (`TRANSPORT=http`)

Quando avviato su HTTP (`http://<HOST>:<PORT>/mcp`), il server espone due endpoint di controllo privi di lock verso Qdrant:

- `GET /health`: sempre pubblico; restituisce stato di salute, uptime, disponibilità e versione engine.
- `GET /stats`: protetto se `OMNIMCP_AUTH_TOKEN` è impostato; restituisce metriche persistenti (`UsageTracker`), statistiche per server/tool, serie oraria 24h e ultimi 20 errori.

## 3. Autenticazione opzionale (`OMNIMCP_AUTH_TOKEN`)

Se `OMNIMCP_AUTH_TOKEN` è configurato:
- `GET /health` rimane accessibile per readiness/healthcheck.
- Tutte le richieste verso `/mcp` e `/stats` richiedono uno tra:
  - Header `Authorization: Bearer <token>`
  - Header `X-API-Key: <token>`
- In assenza di token valido il middleware risponde con `401 Unauthorized`.
