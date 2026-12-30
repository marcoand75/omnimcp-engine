import json

import pytest
from starlette.testclient import TestClient
from starlette.middleware import Middleware

from omnimcp.mcp_engine import MCPEngine
from omnimcp.mcp_server import MCPServer, _AuthTokenMiddleware
from omnimcp.services.usage import UsageTracker
from omnimcp.settings import ApiKeysSettings
from omnimcp.types import McpServersConfig, McpStartupConfig


def _make_settings(tmp_path, **overrides):
    data = {
        "CONFIG_PATH": "mcp-servers.example.json",
        "TOOL_OFFLOADED_DATA_PATH": str(tmp_path / "offload"),
        "QDRANT_DATA_PATH": ":memory:",
        "DIMENSIONS": 4,
    }
    data.update(overrides)
    return ApiKeysSettings(**data)


def test_usage_tracker_records_persists_and_snapshots(tmp_path):
    stats_file = tmp_path / "usage_stats.json"
    tracker = UsageTracker(stats_path=stats_file)
    tracker.set_indexed_tools({"fs": 12, "git": 5})
    tracker.record_request("execute_tool")
    tracker.record_search("read file", results_count=3)
    tracker.record_tool_call("fs", "read_file", True, 42.5)
    tracker.record_tool_call("fs", "write_file", False, 100.0, error="permission denied")
    tracker.save(force=True)

    assert stats_file.exists()
    raw = json.loads(stats_file.read_text(encoding="utf-8"))
    assert raw["total_tool_calls"] == 2
    assert raw["total_tool_errors"] == 1

    # Reload into a fresh tracker to verify persistence across restarts
    reloaded = UsageTracker(stats_path=stats_file)
    snap = reloaded.snapshot(
        server_states={"fs": "running", "git": "stopped"},
        indexed_servers=["fs", "git"],
        ignored_servers=[],
        host="127.0.0.1",
        port=18000,
        transport="http",
        qdrant_mode="memory",
        version="0.2.1",
    )
    assert snap["totals"]["requests"] == 1
    assert snap["totals"]["searches"] == 1
    assert snap["totals"]["tool_calls"] == 2
    assert snap["totals"]["tool_errors"] == 1
    assert snap["totals"]["error_rate"] == 50.0
    assert snap["servers"]["fs"]["calls"] == 2
    assert snap["servers"]["fs"]["errors"] == 1
    assert snap["servers"]["fs"]["indexed_tools"] == 12
    assert snap["servers"]["fs"]["state"] == "running"
    assert snap["indexed_tools_count"] == 17
    assert len(snap["hourly"]) == 24
    assert len(snap["top_tools"]) == 2
    assert snap["recent_errors"][0]["message"] == "permission denied"


async def test_http_health_stats_and_optional_auth(tmp_path):
    settings = _make_settings(tmp_path, OMNIMCP_AUTH_TOKEN="secret-tok-123")
    config = McpServersConfig(mcpServers={"fs": McpStartupConfig(command="npx")})

    async with MCPEngine(api_keys_settings=settings, mcp_config=config, mode="serve") as engine:
        engine.usage_tracker.record_tool_call("fs", "read_file", True, 18.0)
        server = MCPServer(engine)
        app = server.mcp.http_app(
            middleware=[Middleware(_AuthTokenMiddleware, token="secret-tok-123")]
        )
        client = TestClient(app)

        # /health is always accessible for liveness probes
        r_health = client.get("/health")
        assert r_health.status_code == 200
        body = r_health.json()
        assert body["status"] == "ok"
        assert body["auth_required"] is True

        # /stats requires valid Bearer or X-API-Key when token is set
        assert client.get("/stats").status_code == 401
        assert client.get("/stats", headers={"Authorization": "Bearer wrong"}).status_code == 401

        r_stats_bearer = client.get("/stats", headers={"Authorization": "Bearer secret-tok-123"})
        assert r_stats_bearer.status_code == 200
        assert r_stats_bearer.json()["totals"]["tool_calls"] == 1

        r_stats_key = client.get("/stats", headers={"X-API-Key": "secret-tok-123"})
        assert r_stats_key.status_code == 200
        assert r_stats_key.json()["servers"]["fs"]["calls"] == 1
