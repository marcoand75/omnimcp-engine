# Security Policy / Politica di sicurezza

## Segnalare una vulnerabilità / Reporting a vulnerability

**Non aprire una issue pubblica per un problema di sicurezza.**
**Do not open a public issue for a security problem.**

Usa la segnalazione privata di GitHub: **Security → Report a vulnerability** su
<https://github.com/marcoand75/omnimcp-engine>, oppure contatta il manutentore
Marco Andreacchio (`marcoand75@gmail.com`). / Use GitHub's private reporting
(**Security → Report a vulnerability**) or email `marcoand75@gmail.com`.

Includi componente, passi di riproduzione, impatto e versione/commit testato.

## Modello di sicurezza / Security model

- **Rete e autenticazione:** su reti LAN imposta `OMNIMCP_AUTH_TOKEN` per
  proteggere `/mcp` e `/stats` con header `Authorization: Bearer <token>` o
  `X-API-Key: <token>`. Solo `GET /health` resta pubblico per il monitoring.
- **Segreti:** non scrivere API key in chiaro in `mcp-servers.json`; usa
  `{env:VAR}` con `MCP_ENV_FILE` (`mcp-servers.env`).
- **Path traversal:** `ContentManager` valida tutti i `ref_id` prima dell'accesso
  al filesystem.
- **Storage:** Qdrant embedded usa lock esclusivo; avvia un solo processo per
  cartella `qdrant_data/`.

## Versioni supportate / Supported versions

Solo l'ultima release riceve correzioni di sicurezza.
