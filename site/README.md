# Sito progetto — OmniMCP Engine (`site/`)

Sito statico bilingue IT/EN pubblicato su GitHub Pages (`https://marcoand75.github.io/omnimcp-engine/`), conforme a `SITE_STANDARD.md` v2.1.

## Pagine

- `index.html`: panoramica router `semantic_router`, confronto token, stat bar automatiche e filiera `omnimcp-engine` → `OmniMCP-Studio`.
- `architecture.html`: ciclo di vita server MCP, indicizzazione vettoriale Qdrant, `IndexCache` SHA-256, `UsageTracker` atomico e bridge ZeroMQ.
- `operations.html`: guida CLI (`index`, `serve --skip-index`, `--version`), endpoint HTTP (`/health`, `/stats`, `OMNIMCP_AUTH_TOKEN`) e test `pytest`.
- `configuration.html`: riferimento `.env` completo, modalità Qdrant e compatibilità provider OpenAI-compatibili (NVIDIA NIM, locali).
- `changelog.html`: cronologia release (`0.1.1` → `0.3.1`), link `CHANGELOG.md`, `NOTICE.md` e `THIRD-PARTY-NOTICES.txt`.
- `404.html`: pagina errore con fallback bilingue e link rapidi.

## Aggiornamento statistiche e validazione

```powershell
# Aggiorna contatori (moduli, righe Python, test pytest, versione)
pwsh -NoProfile -File tools/site_update.ps1

# Verifica coerenza standard v2.1, link interni, GTM/GA4 e bilinguismo
python tools/check_site.py --config site.config.json
```
