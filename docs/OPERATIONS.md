# Operatività CLI e Manutenzione

[English version](en/OPERATIONS.md)

## 1. Comandi principali

```bash
# Verifica versione pacchetto installato
uv run omnimcp --version

# Indicizzazione manuale completa (ignora cooldown dei fallimenti precedenti)
uv run omnimcp index --config-path ./mcp-servers.json

# Avvio gateway HTTP su http://localhost:8000/mcp
uv run omnimcp serve --config-path ./mcp-servers.json

# Avvio rapido saltando la re-indicizzazione se Qdrant contiene gia' server indicizzati
uv run omnimcp serve --config-path ./mcp-servers.json --skip-index
```

Su `serve`, l'output diagnostico e il banner di avvio scrivono sempre su `stderr`, mantenendo `stdout` pulito in modalità `--transport stdio`.

## 2. Cache schemi (`index_cache.json`) e avvio rapido

- Ad ogni indicizzazione, OmniMCP confronta l'impronta SHA-256 di ogni tool con `index_cache.json`.
- I tool invariati mantengono descrizioni e vettori esistenti senza effettuare chiamate LLM o di embedding superflue.
- Se un server fallisce durante `serve`, viene segnato in cooldown per `INDEX_RETRY_COOLDOWN_SECONDS` secondi; il comando esplicito `omnimcp index` forza sempre un nuovo tentativo.

## 3. Verifiche e test automatici

```bash
# Suite completa pytest (31 test in ambiente isolato)
uv run --frozen pytest -v

# Check stato endpoint locale quando il server HTTP è attivo
curl http://localhost:8000/health
curl http://localhost:8000/stats
```

## 4. Risoluzione problemi rapida

- **Lock esclusivo Qdrant su Windows**: se `QDRANT_DATA_PATH` punta a una cartella locale, solo un processo `omnimcp` alla volta può aprirlo. Per leggere metriche live usa `GET /health` o `GET /stats`.
- **Errore `401 Unauthorized` su `/mcp` o `/stats`**: verifica `OMNIMCP_AUTH_TOKEN` e invia `Authorization: Bearer <token>` oppure `X-API-Key: <token>`.
- **Server esterni senza structured outputs**: imposta `DESCRIPTOR_STRUCTURED_OUTPUT=false` nel `.env`.
