# Contributing / Contribuzione

Grazie per il supporto a **OmniMCP Engine** (`marcoand75/omnimcp-engine`),
derivato da [milkymap/omnimcp](https://github.com/milkymap/omnimcp) (MIT © Ibrahima BA)
e mantenuto come motore vendored per [OmniMCP-Studio](https://github.com/marcoand75/omnimcp-studio).

## Verifiche prima di aprire una PR / Checks before opening a PR

```powershell
uv sync --frozen
uv run --frozen pytest -v
uv run --frozen python tools/check_site.py
uv build
```

- Mantieni intatti `LICENSE` e il testo di copyright originale di Ibrahima BA.
- Documenta ogni modifica sostanziale in `NOTICE.md` e `CHANGELOG.md` (IT/EN).
- Nessun segreto (`.env`, `mcp-servers.env`, `mcp-servers.json` personali) nei diff.
- Sincronizza il codice verso `OmniMCP-Studio/vendor/omnimcp` dopo le modifiche.
