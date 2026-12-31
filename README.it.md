<div align="center">

# OmniMCP Engine

**Router semantico per ecosistemi MCP**

*Scopri ed esegui tool tra decine di server MCP senza saturare il contesto dell'LLM*

[![Release](https://img.shields.io/github/v/release/marcoand75/omnimcp-engine?label=Release)](https://github.com/marcoand75/omnimcp-engine/releases)
[![License](https://img.shields.io/github/license/marcoand75/omnimcp-engine)](https://github.com/marcoand75/omnimcp-engine/blob/main/LICENSE)
[![CI](https://github.com/marcoand75/omnimcp-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/marcoand75/omnimcp-engine/actions/workflows/ci.yml)
[![Website](https://img.shields.io/badge/Docs-marcoand75.github.io%2Fomnimcp--engine-37d4a0)](https://marcoand75.github.io/omnimcp-engine/)
[![OmniMCP-Studio](https://img.shields.io/badge/App-OmniMCP--Studio-ffa940)](https://github.com/marcoand75/omnimcp-studio)
[![Author](https://img.shields.io/badge/Maintainer-marcoand75-5b6bff)](https://marcoand75.github.io/)

**[English README](README.md)** · **[Documentazione tecnica](docs/README.md)** · **[App Desktop (OmniMCP-Studio)](https://github.com/marcoand75/omnimcp-studio)**

</div>

---

![Panoramica OmniMCP Semantic Router](assets/omnimcp-hero.svg)

## Panoramica

**OmniMCP Engine** (`marcoand75/omnimcp-engine`) è il motore router semantico personalizzato e verificato per Windows, endpoint OpenAI-compatibili e **[OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio)** (`vendor/omnimcp`).

Invece di esporre al modello decine di definizioni JSON (50K+ token sprecati), OmniMCP espone un **unico meta-tool chiamato `semantic_router` (~500 token)**:

1. **Ricerca semantica (`search_tools`)**: individua i tool più rilevanti per intento usando embedding e Qdrant.
2. **Caricamento progressivo (`get_tool_details`)**: legge lo schema JSON completo solo per il tool scelto.
3. **Avvio pigro & esecuzione (`execute_tool` / `manage_server`)**: avvia i server MCP on demand via ZeroMQ.
4. **Offloading contenuti (`get_content`)**: salva risposte lunghe, immagini e audio su disco mantenendo pulita la finestra di contesto.

## Novità v0.3+ rispetto all'upstream (`milkymap/omnimcp`)

- **Compatibilità Windows `asyncio` (`WindowsSelectorEventLoopPolicy`)**: elimina il `RuntimeWarning` di `pyzmq` / Tornado su Windows.
- **Provider OpenAI-compatibili & override per servizio**: supporto `OPENAI_BASE_URL`, override `EMBEDDING_*` / `DESCRIPTOR_*` / `VISION_*`, chiave opzionale per endpoint locali, `DESCRIPTOR_STRUCTURED_OUTPUT=false`, `EMBEDDING_SEND_DIMENSIONS=false`, input asimmetrici NVIDIA/custom.
- **Cache schemi SHA-256 (`index_cache.json`) e `--skip-index`**: evita chiamate LLM ridondanti su tool invariati e accelera `omnimcp serve`.
- **Telemetria atomica & HTTP lock-free**: endpoint `GET /health` e `GET /stats` + persistenza `usage_stats.json` senza bloccare il lock esclusivo Qdrant.
- **Sicurezza LAN opzionale (`OMNIMCP_AUTH_TOKEN`)**: protegge `/mcp` e `/stats` tramite `Authorization: Bearer` o `X-API-Key`.
- **Resilienza chiamate LLM e ZMQ**: `LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, fix `CancelledError` Python 3.12 e timeout di sicurezza ZeroMQ.

## Avvio rapido

```bash
git clone https://github.com/marcoand75/omnimcp-engine.git
cd omnimcp-engine
uv sync --frozen

cp .env.example .env
# Configura OPENAI_API_KEY (o endpoint compatibile), CONFIG_PATH, QDRANT_DATA_PATH, TOOL_OFFLOADED_DATA_PATH

uv run --frozen omnimcp index --config-path ./mcp-servers.json
uv run --frozen omnimcp serve --config-path ./mcp-servers.json --skip-index
```

### Verifica & Test

```bash
uv run --frozen pytest -v
uv run --frozen python tools/check_site.py --config site.config.json
uv build
```

## Documentazione

| Risorsa | Descrizione |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Componenti interni, cache schemi e flusso ZMQ/Qdrant |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Tutte le variabili d'ambiente `.env` e Qdrant |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Comandi CLI (`index`, `serve --skip-index`, `--version`) e troubleshooting |
| [docs/API.md](docs/API.md) | Operazioni `semantic_router`, `/health`, `/stats` e `OMNIMCP_AUTH_TOKEN` |
| [docs/RELEASE.md](docs/RELEASE.md) | Checklist rilascio pacchetti e allineamento Studio |
| [marcoand75.github.io/omnimcp-engine](https://marcoand75.github.io/omnimcp-engine/) | Sito ufficiale bilingue IT/EN |

## Autore, Attribuzioni & Licenza

- **Manutentore / Fork**: **Marco Andreacchio** ([marcoand75](https://github.com/marcoand75) · [marcoand75.github.io](https://marcoand75.github.io/))
- **Progetto originale upstream**: **OmniMCP** © 2025 **Ibrahima BA** ([milkymap/omnimcp](https://github.com/milkymap/omnimcp))
- **Licenza**: **MIT License** — vedi [LICENSE](LICENSE), [NOTICE.md](NOTICE.md) e [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).
