"""Persistent schema-hash cache for MCP tool descriptions and failure cooldowns."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from ..log import logger

_SAVE_DEBOUNCE_SECONDS = 2.0


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical_json(obj: Any) -> str:
    try:
        return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    except TypeError:
        return str(obj)


def tool_signature(server_name: str, tool_name: str, tool_description: str, tool_schema: Any, model_name: str = "") -> str:
    """Stable SHA-256 fingerprint of a tool's definition (plus descriptor model)."""
    raw = f"{server_name}\0{tool_name}\0{tool_description or ''}\0{canonical_json(tool_schema)}\0{model_name}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def server_signature(tools: list, model_name: str = "") -> str:
    """Stable SHA-256 fingerprint of all tools exposed by an MCP server."""
    parts = sorted(
        f"{t.name}\0{t.description or ''}\0{canonical_json(getattr(t, 'inputSchema', {}))}"
        for t in tools
    )
    raw = f"{model_name}\n" + "\n".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class IndexCache:
    """Caches generated tool descriptions by content hash and tracks failed-server cooldowns.

    Benefits:
    - Unchanged tools are never sent to the LLM again (0 extra API calls).
    - Partial indexing progress survives crashes or rate limits (already described tools stay cached).
    - Broken/offline servers enter a temporary cooldown during automatic `serve` startup so they
      do not stall HTTP startup on every restart. Manual `index` ignores the cooldown.
    """

    def __init__(self, cache_path: Optional[Path] = None) -> None:
        self.cache_path = Path(cache_path) if cache_path else None
        self._lock = threading.RLock()
        self._dirty = False
        self._last_save = 0.0
        self.tools: Dict[str, Dict[str, Any]] = {}
        self.servers: Dict[str, Dict[str, Any]] = {}
        if self.cache_path is not None:
            self.load()

    def load(self) -> None:
        if self.cache_path is None or not self.cache_path.exists():
            return
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to load index cache from {self.cache_path}: {exc}")
            return
        if not isinstance(data, dict):
            return
        with self._lock:
            if isinstance(data.get("tools"), dict):
                self.tools = data["tools"]
            if isinstance(data.get("servers"), dict):
                self.servers = data["servers"]

    def save(self, *, force: bool = False) -> None:
        if self.cache_path is None:
            return
        with self._lock:
            if not force and not self._dirty:
                return
            now = time.monotonic()
            if not force and (now - self._last_save) < _SAVE_DEBOUNCE_SECONDS:
                return
            payload = {
                "schema_version": 1,
                "updated_at": _iso_now(),
                "tools": self.tools,
                "servers": self.servers,
            }
            self._dirty = False
            self._last_save = now
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(self.cache_path.suffix + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.cache_path)
        except Exception as exc:
            logger.warning(f"Failed to persist index cache to {self.cache_path}: {exc}")

    def _maybe_save(self) -> None:
        self._dirty = True
        self.save(force=False)

    # ------------------------------------------------------------ tool cache
    def get_tool_description(self, signature: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            entry = self.tools.get(signature)
            return dict(entry) if isinstance(entry, dict) else None

    def set_tool_description(self, signature: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            self.tools[signature] = {
                "title": payload.get("title", ""),
                "summary": payload.get("summary", ""),
                "utterances": list(payload.get("utterances") or []),
                "updated_at": _iso_now(),
            }
            self._maybe_save()

    # ---------------------------------------------------------- server state
    def get_server_hash(self, server_name: str) -> str:
        with self._lock:
            return str((self.servers.get(server_name) or {}).get("schema_hash", ""))

    def mark_server_indexed(self, server_name: str, schema_hash: str, nb_tools: int) -> None:
        with self._lock:
            self.servers[server_name] = {
                "schema_hash": schema_hash,
                "nb_tools": int(nb_tools),
                "last_indexed_at": _iso_now(),
                "fail_count": 0,
                "last_failed_epoch": 0.0,
                "last_error": "",
            }
            self._maybe_save()

    def mark_server_failed(self, server_name: str, error: str) -> None:
        with self._lock:
            entry = self.servers.setdefault(server_name, {})
            entry["fail_count"] = int(entry.get("fail_count", 0)) + 1
            entry["last_failed_epoch"] = time.time()
            entry["last_error"] = str(error)[:240]
            self._maybe_save()

    def in_failure_cooldown(self, server_name: str, cooldown_seconds: float) -> tuple[bool, float]:
        """Return (is_cooling_down, remaining_seconds)."""
        if cooldown_seconds <= 0:
            return False, 0.0
        with self._lock:
            entry = self.servers.get(server_name)
            if not isinstance(entry, dict):
                return False, 0.0
            last_fail = float(entry.get("last_failed_epoch", 0.0) or 0.0)
            if last_fail <= 0:
                return False, 0.0
            elapsed = time.time() - last_fail
            remaining = cooldown_seconds - elapsed
            return (remaining > 0), max(remaining, 0.0)
