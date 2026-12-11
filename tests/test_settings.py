import pytest
from pydantic import ValidationError

from omnimcp.settings import ApiKeysSettings


def _base_kwargs(**overrides):
    data = {
        "CONFIG_PATH": "mcp-servers.example.json",
        "TOOL_OFFLOADED_DATA_PATH": "./offload",
        "QDRANT_DATA_PATH": ":memory:",
    }
    data.update(overrides)
    return data


def test_settings_accepts_in_memory_and_optional_openai_key():
    s = ApiKeysSettings(**_base_kwargs())
    assert s.QDRANT_DATA_PATH == ":memory:"
    assert s.OPENAI_API_KEY is None
    assert s.TRANSPORT == "http"
    assert s.MCP_TOOL_AUTOSTART is True


def test_settings_normalizes_blank_strings_to_none():
    s = ApiKeysSettings(
        **_base_kwargs(
            OPENAI_API_KEY="   ",
            OPENAI_BASE_URL="",
            EMBEDDING_QUERY_INPUT_TYPE="  ",
        )
    )
    assert s.OPENAI_API_KEY is None
    assert s.OPENAI_BASE_URL is None
    assert s.EMBEDDING_QUERY_INPUT_TYPE is None


def test_settings_rejects_missing_qdrant_config():
    with pytest.raises(ValidationError, match="Qdrant connection not configured"):
        ApiKeysSettings(
            CONFIG_PATH="mcp-servers.example.json",
            TOOL_OFFLOADED_DATA_PATH="./offload",
        )


def test_settings_rejects_blank_qdrant_path():
    with pytest.raises(ValidationError, match="Qdrant connection not configured"):
        ApiKeysSettings(**_base_kwargs(QDRANT_DATA_PATH="   "))


def test_settings_rejects_both_qdrant_path_and_url():
    with pytest.raises(ValidationError, match="Cannot use both QDRANT_DATA_PATH and QDRANT_URL"):
        ApiKeysSettings(**_base_kwargs(QDRANT_URL="http://localhost:6333"))


def test_settings_rejects_qdrant_api_key_without_url():
    with pytest.raises(ValidationError, match="QDRANT_API_KEY requires QDRANT_URL"):
        ApiKeysSettings(**_base_kwargs(QDRANT_API_KEY="secret"))


def test_settings_validates_bounds():
    with pytest.raises(ValidationError):
        ApiKeysSettings(**_base_kwargs(PORT=70000))
    with pytest.raises(ValidationError):
        ApiKeysSettings(**_base_kwargs(DIMENSIONS=0))
    with pytest.raises(ValidationError):
        ApiKeysSettings(**_base_kwargs(MCP_SERVER_EMBEDDING_WEIGHTS=1.5))
