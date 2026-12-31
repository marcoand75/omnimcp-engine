# Guida al Rilascio — OmniMCP Engine

[English version](en/RELEASE.md)

## 1. Checklist pre-rilascio

1. Aggiornare la versione in:
   - `pyproject.toml` (`version`)
   - `src/omnimcp/__init__.py` (`_package_version()` fallback)
   - `src/omnimcp/mcp_server.py` (`_stats_snapshot()` fallback)
   - `CHANGELOG.md` e `NOTICE.md`
   - `docs/RELEASE_NOTES/<version>.md`
   - `site/index.html`, `site/changelog.html`, `site/assets/stats.js`, `site/sitemap.xml`
2. Sincronizzare la lockfile ed eseguire i test:
   ```bash
   uv lock
   uv run --frozen pytest -v
   python tools/check_site.py --config site.config.json
   ```
3. Costruire i pacchetti Python e verificare il CLI:
   ```bash
   uv build
   uv run --frozen omnimcp --version
   ```
4. **Allineamento con OmniMCP-Studio**: ogni modifica in `src/omnimcp/`, `LICENSE`, `NOTICE.md`, `README.md`, `pyproject.toml` deve essere propagata in `OmniMCP-Studio/vendor/omnimcp/` e nel deployment locale `OmniMCP-Studio/omnimcp/`.

## 2. Pubblicazione su GitHub

```bash
git add -A
git commit -m "chore(release): prepare v0.3.1"
git tag v0.3.1
git push origin main --tags
```

Il workflow `.github/workflows/release.yml` esegue automaticamente `pytest`, `check_site.py`, `uv build`, calcola `SHA256SUMS.txt` e pubblica i file `.whl`, `.tar.gz` e checksum su GitHub Releases.
