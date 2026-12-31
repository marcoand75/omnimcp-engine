# Documentazione di OmniMCP Engine

Documentazione tecnica di **OmniMCP Engine** (`marcoand75/omnimcp-engine`), il router semantico MCP usato come motore standalone e come core vendored (`vendor/omnimcp`) di [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio).

> Preferisci l'inglese? Consulta **[docs/en/](en/ARCHITECTURE.md)** e **[README.md](../README.md)**.

## Indice

| Guida (IT) | Guide (EN) | Contenuto |
|---|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | [en/ARCHITECTURE.md](en/ARCHITECTURE.md) | Moduli Python, pattern meta-tool `semantic_router`, cache schemi, telemetria atomica e trasporto ZMQ/Qdrant. |
| [CONFIGURATION.md](CONFIGURATION.md) | [en/CONFIGURATION.md](en/CONFIGURATION.md) | Variabili d'ambiente `.env`, override per provider/servizio, Qdrant locale/remoto e sicurezza HTTP. |
| [OPERATIONS.md](OPERATIONS.md) | [en/OPERATIONS.md](en/OPERATIONS.md) | CLI (`index`, `serve --skip-index`, `--version`), ciclo di vita server MCP e diagnostica test. |
| [API.md](API.md) | [en/API.md](en/API.md) | Operazioni `semantic_router`, endpoint HTTP `/health`, `/stats`, `/mcp` e middleware `OMNIMCP_AUTH_TOKEN`. |
| [RELEASE.md](RELEASE.md) | [en/RELEASE.md](en/RELEASE.md) | Versioning, build wheel/sdist con `uv`, sincronizzazione in OmniMCP-Studio e pubblicazione GitHub Release. |

## Risorse correlate

- README principale: [README.md](../README.md) · [README.it.md](../README.it.md)
- Sito statico bilingue: [marcoand75.github.io/omnimcp-engine](https://marcoand75.github.io/omnimcp-engine/)
- Applicazione desktop Windows: [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio)
- Changelog & Attribuzioni: [CHANGELOG.md](../CHANGELOG.md) · [NOTICE.md](../NOTICE.md) · [THIRD-PARTY-NOTICES.txt](../THIRD-PARTY-NOTICES.txt) · [LICENSE](../LICENSE)
