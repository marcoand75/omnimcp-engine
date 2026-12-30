from typing import Any, Literal, Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings

_OPTIONAL_STR_FIELDS = (
    "MCP_ENV_FILE",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "EMBEDDING_API_KEY",
    "EMBEDDING_BASE_URL",
    "DESCRIPTOR_API_KEY",
    "DESCRIPTOR_BASE_URL",
    "VISION_API_KEY",
    "VISION_BASE_URL",
    "EMBEDDING_QUERY_INPUT_TYPE",
    "EMBEDDING_DOCUMENT_INPUT_TYPE",
    "QDRANT_DATA_PATH",
    "QDRANT_URL",
    "QDRANT_API_KEY",
    "USAGE_STATS_PATH",
    "INDEX_CACHE_PATH",
    "OMNIMCP_AUTH_TOKEN",
)


class ApiKeysSettings(BaseSettings):
    """Runtime configuration for OmniMCP CLI, engine, and services."""

    # CLI / Server settings
    CONFIG_PATH: str = Field(validation_alias="CONFIG_PATH")
    # Dedicated dotenv file with API keys for MCP servers (referenced via {env:VAR} in mcp-servers.json)
    MCP_ENV_FILE: Optional[str] = Field(default=None, validation_alias="MCP_ENV_FILE")
    TRANSPORT: Literal["http", "stdio"] = Field("http", validation_alias="TRANSPORT")
    HOST: str = Field("localhost", validation_alias="HOST")
    PORT: int = Field(8000, ge=1, le=65535, validation_alias="PORT")

    # API Keys (optional: local OpenAI-compatible endpoints without auth are supported)
    OPENAI_API_KEY: Optional[str] = Field(default=None, validation_alias="OPENAI_API_KEY")
    # Generic OpenAI-compatible base URL (e.g. https://my-server/v1). Empty = official OpenAI.
    OPENAI_BASE_URL: Optional[str] = Field(default=None, validation_alias="OPENAI_BASE_URL")

    # Per-service overrides: fall back to OPENAI_API_KEY / OPENAI_BASE_URL when unset.
    EMBEDDING_API_KEY: Optional[str] = Field(default=None, validation_alias="EMBEDDING_API_KEY")
    EMBEDDING_BASE_URL: Optional[str] = Field(default=None, validation_alias="EMBEDDING_BASE_URL")
    DESCRIPTOR_API_KEY: Optional[str] = Field(default=None, validation_alias="DESCRIPTOR_API_KEY")
    DESCRIPTOR_BASE_URL: Optional[str] = Field(default=None, validation_alias="DESCRIPTOR_BASE_URL")
    VISION_API_KEY: Optional[str] = Field(default=None, validation_alias="VISION_API_KEY")
    VISION_BASE_URL: Optional[str] = Field(default=None, validation_alias="VISION_BASE_URL")

    # Model settings
    DESCRIPTOR_MODEL_NAME: str = Field("gpt-4.1-mini", validation_alias="DESCRIPTOR_MODEL_NAME")
    EMBEDDING_MODEL_NAME: str = Field("text-embedding-3-small", validation_alias="EMBEDDING_MODEL_NAME")
    VISION_MODEL_NAME: str = Field("gpt-4.1-mini", validation_alias="VISION_MODEL_NAME")
    DIMENSIONS: int = Field(1024, gt=0, validation_alias="DIMENSIONS")

    # OpenAI-compatible quirks
    # Set DESCRIPTOR_STRUCTURED_OUTPUT=false for servers without json_schema/structured outputs.
    DESCRIPTOR_STRUCTURED_OUTPUT: bool = Field(True, validation_alias="DESCRIPTOR_STRUCTURED_OUTPUT")
    # Send the `dimensions` parameter to the embedding endpoint (disable for models that reject it).
    EMBEDDING_SEND_DIMENSIONS: bool = Field(True, validation_alias="EMBEDDING_SEND_DIMENSIONS")
    # input_type values for asymmetric embedding models (e.g. NVIDIA: query/passage). Empty = don't send.
    EMBEDDING_QUERY_INPUT_TYPE: Optional[str] = Field(default=None, validation_alias="EMBEDDING_QUERY_INPUT_TYPE")
    EMBEDDING_DOCUMENT_INPUT_TYPE: Optional[str] = Field(default=None, validation_alias="EMBEDDING_DOCUMENT_INPUT_TYPE")

    # Storage settings
    INDEX_NAME: str = Field("omnimcp_idx", min_length=1, validation_alias="INDEX_NAME")
    TOOL_OFFLOADED_DATA_PATH: str = Field(min_length=1, validation_alias="TOOL_OFFLOADED_DATA_PATH")
    # Optional persistent usage statistics JSON path (defaults next to TOOL_OFFLOADED_DATA_PATH)
    USAGE_STATS_PATH: Optional[str] = Field(default=None, validation_alias="USAGE_STATS_PATH")
    # Optional persistent tool-description schema-hash cache JSON path
    INDEX_CACHE_PATH: Optional[str] = Field(default=None, validation_alias="INDEX_CACHE_PATH")
    # Skip automatic indexing on `omnimcp serve` when indexed servers already exist
    SKIP_INDEX_ON_SERVE: bool = Field(False, validation_alias="SKIP_INDEX_ON_SERVE")
    # Cooldown (seconds) before `serve` retries a server that failed indexing (manual `index` ignores this)
    INDEX_RETRY_COOLDOWN_SECONDS: int = Field(3600, ge=0, validation_alias="INDEX_RETRY_COOLDOWN_SECONDS")
    # HTTP timeout and SDK retries for OpenAI-compatible descriptor calls (prevents 600s stalls on 429s)
    LLM_REQUEST_TIMEOUT_SECONDS: float = Field(30.0, gt=0, validation_alias="LLM_REQUEST_TIMEOUT_SECONDS")
    LLM_MAX_RETRIES: int = Field(1, ge=0, le=10, validation_alias="LLM_MAX_RETRIES")
    # Optional Bearer / X-API-Key token protecting HTTP /mcp and /stats endpoints
    OMNIMCP_AUTH_TOKEN: Optional[str] = Field(default=None, validation_alias="OMNIMCP_AUTH_TOKEN")

    # Qdrant connection settings (3 modes: local path, in-memory, or remote URL)
    QDRANT_DATA_PATH: Optional[str] = Field(default=None, validation_alias="QDRANT_DATA_PATH")
    QDRANT_URL: Optional[str] = Field(default=None, validation_alias="QDRANT_URL")
    QDRANT_API_KEY: Optional[str] = Field(default=None, validation_alias="QDRANT_API_KEY")

    # Rate limiting
    MCP_SERVER_INDEX_RATE_LIMIT: int = Field(3, ge=1, validation_alias="MCP_SERVER_INDEX_RATE_LIMIT")
    MCP_SERVER_TOOL_INDEX_RATE_LIMIT: int = Field(32, ge=1, validation_alias="MCP_SERVER_TOOL_INDEX_RATE_LIMIT")

    # Background queue settings
    BACKGROUND_MCP_TOOL_QUEUE_MAX_SUBSCRIBERS: int = Field(8, ge=1, validation_alias="BACKGROUND_MCP_TOOL_QUEUE_MAX_SUBSCRIBERS")
    BACKGROUND_MCP_TOOL_QUEUE_SIZE: int = Field(64, ge=1, validation_alias="BACKGROUND_MCP_TOOL_QUEUE_SIZE")

    # Other settings
    MCP_SERVER_EMBEDDING_WEIGHTS: float = Field(0.1, ge=0.0, le=1.0, validation_alias="MCP_SERVER_EMBEDDING_WEIGHTS")
    MCP_SERVER_POLLING_INTERVAL_MS: int = Field(5000, ge=50, validation_alias="MCP_SERVER_POLLING_INTERVAL_MS")
    # Consecutive transient errors tolerated in an MCP server loop before shutting it down
    MCP_SERVER_MAX_LOOP_ERRORS: int = Field(10, ge=1, validation_alias="MCP_SERVER_MAX_LOOP_ERRORS")
    MAX_RESULT_TOKENS: int = Field(5000, gt=0, validation_alias="MAX_RESULT_TOKENS")
    DESCRIBE_IMAGES: bool = Field(True, validation_alias="DESCRIBE_IMAGES")
    # Auto-start stopped MCP servers on execute_tool to avoid wasted round-trips
    MCP_TOOL_AUTOSTART: bool = Field(True, validation_alias="MCP_TOOL_AUTOSTART")

    @field_validator(*_OPTIONAL_STR_FIELDS, mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped if stripped else None
        return value

    @model_validator(mode="after")
    def validate_qdrant_config(self):
        """Validate that exactly one Qdrant connection mode is configured."""
        has_path = self.QDRANT_DATA_PATH is not None
        has_url = self.QDRANT_URL is not None

        if not has_path and not has_url:
            raise ValueError(
                "Qdrant connection not configured. Provide either:\n"
                "  - QDRANT_DATA_PATH for local file storage (e.g., '/path/to/qdrant_data')\n"
                "  - QDRANT_DATA_PATH=':memory:' for in-memory storage\n"
                "  - QDRANT_URL for remote server (Docker or Qdrant Cloud)"
            )

        if has_path and has_url:
            raise ValueError(
                "Cannot use both QDRANT_DATA_PATH and QDRANT_URL. Choose one connection mode:\n"
                "  - QDRANT_DATA_PATH for local/in-memory storage\n"
                "  - QDRANT_URL for remote server"
            )

        if self.QDRANT_API_KEY and not has_url:
            raise ValueError(
                "QDRANT_API_KEY requires QDRANT_URL. "
                "API key authentication is only used with remote Qdrant servers."
            )

        return self
