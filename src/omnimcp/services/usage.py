"""Lightweight persistent usage & performance tracker for OmniMCP."""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..log import logger

_SAVE_DEBOUNCE_SECONDS = 2.0
_MAX_RECENT_ERRORS = 20
_MAX_HOURLY_BUCKETS = 48


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_now() -> str:
    return _utc_now().isoformat(timespec="seconds")


def _hour_key(dt: Optional[datetime] = None) -> str:
    return (dt or _utc_now()).strftime("%Y-%m-%dT%H")


class UsageTracker:
    """Tracks requests, semantic searches, and per-server/per-tool executions.

    Persists atomically to a JSON file so statistics survive restarts and can
    be read without touching Qdrant's exclusive local file lock.
    """

    def __init__(self, stats_path: Optional[Path] = None) -> None:
        self.stats_path = Path(stats_path) if stats_path else None
        self._lock = threading.RLock()
        self.started_at = time.time()
        self.started_at_iso = _iso_now()
        self._last_save_monotonic = 0.0
        self._dirty = False

        # Persisted cumulative counters
        self.total_requests = 0
        self.total_searches = 0
        self.total_tool_calls = 0
        self.total_tool_errors = 0
        self.servers: Dict[str, Dict[str, Any]] = {}
        self.tools: Dict[str, Dict[str, Any]] = {}
        self.hourly: Dict[str, Dict[str, int]] = {}
        self.recent_errors: List[Dict[str, str]] = []

        # Session-only counters (reset on server restart)
        self.session_requests = 0
        self.session_searches = 0
        self.session_tool_calls = 0
        self.session_tool_errors = 0

        if self.stats_path is not None:
            self.load()

    # ------------------------------------------------------------ persistence
    def load(self) -> None:
        if self.stats_path is None or not self.stats_path.exists():
            return
        try:
            data = json.loads(self.stats_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to load usage stats from {self.stats_path}: {exc}")
            return
        if not isinstance(data, dict):
            return
        with self._lock:
            self.total_requests = int(data.get("total_requests", 0) or 0)
            self.total_searches = int(data.get("total_searches", 0) or 0)
            self.total_tool_calls = int(data.get("total_tool_calls", 0) or 0)
            self.total_tool_errors = int(data.get("total_tool_errors", 0) or 0)
            servers = data.get("servers", {})
            if isinstance(servers, dict):
                self.servers = servers
            tools = data.get("tools", {})
            if isinstance(tools, dict):
                self.tools = tools
            hourly = data.get("hourly", {})
            if isinstance(hourly, dict):
                self.hourly = hourly
            errors = data.get("recent_errors", [])
            if isinstance(errors, list):
                self.recent_errors = errors[-_MAX_RECENT_ERRORS:]

    def save(self, *, force: bool = False) -> None:
        if self.stats_path is None:
            return
        with self._lock:
            if not force and not self._dirty:
                return
            now = time.monotonic()
            if not force and (now - self._last_save_monotonic) < _SAVE_DEBOUNCE_SECONDS:
                return
            self._prune_hourly()
            payload = {
                "schema_version": 1,
                "updated_at": _iso_now(),
                "total_requests": self.total_requests,
                "total_searches": self.total_searches,
                "total_tool_calls": self.total_tool_calls,
                "total_tool_errors": self.total_tool_errors,
                "servers": self.servers,
                "tools": self.tools,
                "hourly": self.hourly,
                "recent_errors": self.recent_errors[-_MAX_RECENT_ERRORS:],
            }
            self._dirty = False
            self._last_save_monotonic = now

        try:
            self.stats_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.stats_path.with_suffix(self.stats_path.suffix + ".tmp")
            tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_path, self.stats_path)
        except Exception as exc:
            logger.warning(f"Failed to persist usage stats to {self.stats_path}: {exc}")

    def _maybe_save(self) -> None:
        self._dirty = True
        self.save(force=False)

    def _ensure_server(self, server_name: str) -> Dict[str, Any]:
        return self.servers.setdefault(
            server_name,
            {
                "calls": 0,
                "ok": 0,
                "errors": 0,
                "total_ms": 0.0,
                "last_used": "",
                "last_tool": "",
                "last_error": "",
                "indexed_tools": 0,
            },
        )

    def _ensure_hour(self) -> Dict[str, int]:
        key = _hour_key()
        return self.hourly.setdefault(
            key,
            {"requests": 0, "searches": 0, "tool_calls": 0, "errors": 0},
        )

    def _prune_hourly(self) -> None:
        if len(self.hourly) <= _MAX_HOURLY_BUCKETS:
            return
        keys = sorted(self.hourly.keys())
        for old_key in keys[:-_MAX_HOURLY_BUCKETS]:
            self.hourly.pop(old_key, None)

    # -------------------------------------------------------------- recording
    def record_request(self, operation: str) -> None:
        with self._lock:
            self.total_requests += 1
            self.session_requests += 1
            self._ensure_hour()["requests"] += 1
            self._maybe_save()

    def record_search(self, query: str = "", results_count: int = 0, duration_ms: float = 0.0) -> None:
        with self._lock:
            self.total_searches += 1
            self.session_searches += 1
            self._ensure_hour()["searches"] += 1
            self._maybe_save()

    def set_indexed_tools(self, counts_by_server: Dict[str, int]) -> None:
        with self._lock:
            for server_name, count in counts_by_server.items():
                entry = self._ensure_server(server_name)
                entry["indexed_tools"] = int(count)
            self._maybe_save()

    def record_tool_call(
        self,
        server_name: str,
        tool_name: str,
        ok: bool,
        duration_ms: float,
        error: Optional[str] = None,
    ) -> None:
        ts = _iso_now()
        ms = max(float(duration_ms), 0.0)
        with self._lock:
            self.total_tool_calls += 1
            self.session_tool_calls += 1
            bucket = self._ensure_hour()
            bucket["tool_calls"] += 1

            srv = self._ensure_server(server_name)
            srv["calls"] = int(srv.get("calls", 0)) + 1
            srv["total_ms"] = float(srv.get("total_ms", 0.0)) + ms
            srv["last_used"] = ts
            srv["last_tool"] = tool_name

            tool_key = f"{server_name}::{tool_name}"
            tl = self.tools.setdefault(
                tool_key,
                {
                    "server": server_name,
                    "tool": tool_name,
                    "calls": 0,
                    "ok": 0,
                    "errors": 0,
                    "total_ms": 0.0,
                    "last_used": "",
                    "last_error": "",
                },
            )
            tl["calls"] = int(tl.get("calls", 0)) + 1
            tl["total_ms"] = float(tl.get("total_ms", 0.0)) + ms
            tl["last_used"] = ts

            if ok:
                srv["ok"] = int(srv.get("ok", 0)) + 1
                tl["ok"] = int(tl.get("ok", 0)) + 1
            else:
                err_msg = (error or "Unknown error")[:240]
                self.total_tool_errors += 1
                self.session_tool_errors += 1
                bucket["errors"] += 1
                srv["errors"] = int(srv.get("errors", 0)) + 1
                srv["last_error"] = err_msg
                tl["errors"] = int(tl.get("errors", 0)) + 1
                tl["last_error"] = err_msg
                self.recent_errors.append(
                    {
                        "ts": ts,
                        "server": server_name,
                        "tool": tool_name,
                        "message": err_msg,
                    }
                )
                self.recent_errors = self.recent_errors[-_MAX_RECENT_ERRORS:]

            self._maybe_save()

    # --------------------------------------------------------------- snapshot
    def snapshot(
        self,
        *,
        server_states: Optional[Dict[str, str]] = None,
        indexed_servers: Optional[List[str]] = None,
        ignored_servers: Optional[List[str]] = None,
        host: Optional[str] = None,
        port: Optional[int] = None,
        transport: Optional[str] = None,
        qdrant_mode: Optional[str] = None,
        queue_size: int = 0,
        version: Optional[str] = None,
        auth_required: bool = False,
    ) -> Dict[str, Any]:
        with self._lock:
            states = dict(server_states or {})
            ignored = set(ignored_servers or [])
            indexed = set(indexed_servers or [])
            all_names = sorted(set(states.keys()) | set(self.servers.keys()) | indexed)

            per_server: Dict[str, Dict[str, Any]] = {}
            total_ms_all = 0.0
            total_indexed_tools = 0
            for name in all_names:
                raw = self.servers.get(name, {})
                calls = int(raw.get("calls", 0))
                ok = int(raw.get("ok", 0))
                errors = int(raw.get("errors", 0))
                total_ms = float(raw.get("total_ms", 0.0))
                indexed_tools = int(raw.get("indexed_tools", 0))
                total_ms_all += total_ms
                total_indexed_tools += indexed_tools
                state = "ignored" if name in ignored else states.get(name, "stopped")
                per_server[name] = {
                    "server": name,
                    "state": state,
                    "indexed": name in indexed or indexed_tools > 0,
                    "indexed_tools": indexed_tools,
                    "calls": calls,
                    "ok": ok,
                    "errors": errors,
                    "avg_ms": round(total_ms / calls, 1) if calls else 0.0,
                    "last_used": raw.get("last_used", ""),
                    "last_tool": raw.get("last_tool", ""),
                    "last_error": raw.get("last_error", ""),
                }

            top_tools = []
            for tl in self.tools.values():
                calls = int(tl.get("calls", 0))
                total_ms = float(tl.get("total_ms", 0.0))
                top_tools.append(
                    {
                        "server": tl.get("server", ""),
                        "tool": tl.get("tool", ""),
                        "calls": calls,
                        "ok": int(tl.get("ok", 0)),
                        "errors": int(tl.get("errors", 0)),
                        "avg_ms": round(total_ms / calls, 1) if calls else 0.0,
                        "last_used": tl.get("last_used", ""),
                        "last_error": tl.get("last_error", ""),
                    }
                )
            top_tools.sort(key=lambda item: (-item["calls"], item["server"], item["tool"]))

            now_utc = _utc_now()
            hourly_series = []
            for offset in range(23, -1, -1):
                key = _hour_key(now_utc - timedelta(hours=offset))
                bucket = self.hourly.get(key, {})
                hourly_series.append(
                    {
                        "hour": key,
                        "label": key[-2:] + ":00",
                        "requests": int(bucket.get("requests", 0)),
                        "searches": int(bucket.get("searches", 0)),
                        "tool_calls": int(bucket.get("tool_calls", 0)),
                        "errors": int(bucket.get("errors", 0)),
                    }
                )

            avg_ms = round(total_ms_all / self.total_tool_calls, 1) if self.total_tool_calls else 0.0
            error_rate = (
                round(self.total_tool_errors * 100.0 / self.total_tool_calls, 1)
                if self.total_tool_calls
                else 0.0
            )
            running_count = sum(1 for state in states.values() if state == "running")

            return {
                "status": "ok",
                "version": version or "",
                "started_at": self.started_at_iso,
                "uptime_s": int(max(time.time() - self.started_at, 0)),
                "transport": transport or "",
                "host": host or "",
                "port": port or 0,
                "qdrant_mode": qdrant_mode or "",
                "auth_required": auth_required,
                "queue_size": queue_size,
                "indexed_servers_count": len(indexed),
                "running_servers_count": running_count,
                "indexed_tools_count": total_indexed_tools,
                "totals": {
                    "requests": self.total_requests,
                    "searches": self.total_searches,
                    "tool_calls": self.total_tool_calls,
                    "tool_errors": self.total_tool_errors,
                    "avg_ms": avg_ms,
                    "error_rate": error_rate,
                },
                "session": {
                    "requests": self.session_requests,
                    "searches": self.session_searches,
                    "tool_calls": self.session_tool_calls,
                    "tool_errors": self.session_tool_errors,
                },
                "servers": per_server,
                "top_tools": top_tools[:50],
                "hourly": hourly_series,
                "recent_errors": list(reversed(self.recent_errors[-_MAX_RECENT_ERRORS:])),
            }
