# Release Guide — OmniMCP Engine

[Versione italiana](../RELEASE.md)

## 1. Pre-Release Checklist

1. Bump version metadata consistently across:
   - `pyproject.toml` (`version`)
   - `src/omnimcp/__init__.py` (`_package_version()` fallback)
   - `src/omnimcp/mcp_server.py` (`_stats_snapshot()` fallback)
   - `CHANGELOG.md` and `NOTICE.md`
   - `docs/RELEASE_NOTES/<version>.md`
   - `site/index.html`, `site/changelog.html`, `site/assets/stats.js`, `site/sitemap.xml`
2. Refresh lockfile and run verification checks:
   ```bash
   uv lock
   uv run --frozen pytest -v
   python tools/check_site.py --config site.config.json
   ```
3. Build Python distribution artifacts and check CLI version:
   ```bash
   uv build
   uv run --frozen omnimcp --version
   ```
4. **Sync with OmniMCP-Studio**: propagate changes in `src/omnimcp/`, `LICENSE`, `NOTICE.md`, `README.md`, and `pyproject.toml` to `OmniMCP-Studio/vendor/omnimcp/` and `OmniMCP-Studio/omnimcp/`.

## 2. Publishing to GitHub

```bash
git add -A
git commit -m "chore(release): prepare v0.3.1"
git tag v0.3.1
git push origin main --tags
```

The `.github/workflows/release.yml` workflow verifies `pytest` and `check_site.py`, runs `uv build`, computes `SHA256SUMS.txt`, and uploads `.whl`, `.tar.gz`, and checksums to GitHub Releases.
