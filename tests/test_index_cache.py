from types import SimpleNamespace

from omnimcp.services.index_cache import IndexCache, server_signature, tool_signature


def test_tool_signature_changes_with_schema_or_model():
    sig1 = tool_signature("fs", "read", "Read a file", {"type": "object", "properties": {"a": {"type": "string"}}}, "m1")
    sig2 = tool_signature("fs", "read", "Read a file", {"properties": {"a": {"type": "string"}}, "type": "object"}, "m1")
    sig3 = tool_signature("fs", "read", "Read a file updated", {"type": "object", "properties": {"a": {"type": "string"}}}, "m1")
    sig4 = tool_signature("fs", "read", "Read a file", {"type": "object", "properties": {"a": {"type": "string"}}}, "m2")
    assert sig1 == sig2  # canonical JSON key ordering
    assert sig1 != sig3
    assert sig1 != sig4


def test_index_cache_persists_descriptions_and_cooldown(tmp_path):
    cache_file = tmp_path / "index_cache.json"
    cache = IndexCache(cache_path=cache_file)

    sig = tool_signature("git", "status", "Git status", {"type": "object"}, "flash")
    cache.set_tool_description(sig, {"title": "Git Status", "summary": "Show status", "utterances": ["status"]})

    t1 = SimpleNamespace(name="status", description="Git status", inputSchema={"type": "object"})
    srv_hash = server_signature([t1], "flash")
    cache.mark_server_indexed("git", srv_hash, 1)
    cache.mark_server_failed("broken_srv", "timeout")
    cache.save(force=True)

    reloaded = IndexCache(cache_path=cache_file)
    assert reloaded.get_tool_description(sig)["title"] == "Git Status"
    assert reloaded.get_server_hash("git") == srv_hash

    cooling, remaining = reloaded.in_failure_cooldown("broken_srv", 3600)
    assert cooling is True and remaining > 0
    cooling_git, _ = reloaded.in_failure_cooldown("git", 3600)
    assert cooling_git is False
    cooling_manual, _ = reloaded.in_failure_cooldown("broken_srv", 0)
    assert cooling_manual is False
