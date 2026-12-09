from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field, model_validator


class ApiKeysSettings(BaseSettings):
    # CLI / Server settings
    CONFIG_PATH: str = Field(validation_alias="CONFIG_PATH")
    # File dotenv dedicato con le API key per i singoli MCP (usato con {env:VAR} in mcp-servers.json)
    MCP_ENV_FILE: Optional[str] = Field(default=None, validation_alias="MCP_ENV_FILE")
    TRANSPORT: str = Field("http", validation_alias="TRANSPORT")
    HOST: str = Field("localhost", validation_alias="HOST")
    PORT: int = Field(8000, validation_alias="PORT")

    # API Keys (opzionali: endpoint locali senza autenticazione sono supportati)
    OPENAI_API_KEY: Optional[str] = Field(default=None, validation_alias="OPENAI_API_KEY")
    # OpenAI-compatible endpoint generico (es. https://my-server/v1). Vuoto = OpenAI ufficiale.
    OPENAI_BASE_URL: Optional[str] = Field(default=None, validation_alias="OPENAI_BASE_URL")

    # Override per servizio: se assenti si ripiega su OPENAI_API_KEY / OPENAI_BASE_URL.
    # Utile per usare modelli distinti in locale (embedding leggero, chat dedicata, vision).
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
    DIMENSIONS: int = Field(1024, validation_alias="DIMENSIONS")

    # OpenAI-compatible quirks
    # Set DESCRIPTOR_STRUCTURED_OUTPUT=false for servers without json_schema/structured outputs.
    DESCRIPTOR_STRUCTURED_OUTPUT: bool = Field(True, validation_alias="DESCRIPTOR_STRUCTURED_OUTPUT")
    # Send the `dimensions` parameter to the embedding endpoint (disable for models that reject it).
    EMBEDDING_SEND_DIMENSIONS: bool = Field(True, validation_alias="EMBEDDING_SEND_DIMENSIONS")
    # input_type values for asymmetric embedding models (e.g. NVIDIA: query/passage). Empty = don't send.
    EMBEDDING_QUERY_INPUT_TYPE: Optional[str] = Field(default=None, validation_alias="EMBEDDING_QUERY_INPUT_TYPE")
    EMBEDDING_DOCUMENT_INPUT_TYPE: Optional[str] = Field(default=None, validation_alias="EMBEDDING_DOCUMENT_INPUT_TYPE")

    # Storage settings
    INDEX_NAME: str = Field("omnimcp_idx", validation_alias="INDEX_NAME")
    TOOL_OFFLOADED_DATA_PATH: str = Field(validation_alias="TOOL_OFFLOADED_DATA_PATH")

    # Qdrant connection settings (3 modes: local path, in-memory, or remote URL)
    QDRANT_DATA_PATH: Optional[str] = Field(default=None, validation_alias="QDRANT_DATA_PATH")
    QDRANT_URL: Optional[str] = Field(default=None, validation_alias="QDRANT_URL")
    QDRANT_API_KEY: Optional[str] = Field(default=None, validation_alias="QDRANT_API_KEY")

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

    # Rate limiting
    MCP_SERVER_INDEX_RATE_LIMIT: int = Field(3, validation_alias="MCP_SERVER_INDEX_RATE_LIMIT")
    MCP_SERVER_TOOL_INDEX_RATE_LIMIT: int = Field(32, validation_alias="MCP_SERVER_TOOL_INDEX_RATE_LIMIT")

    # Background queue settings
    BACKGROUND_MCP_TOOL_QUEUE_MAX_SUBSCRIBERS: int = Field(8, validation_alias="BACKGROUND_MCP_TOOL_QUEUE_MAX_SUBSCRIBERS")
    BACKGROUND_MCP_TOOL_QUEUE_SIZE: int = Field(64, validation_alias="BACKGROUND_MCP_TOOL_QUEUE_SIZE")

    # Other settings
    MCP_SERVER_EMBEDDING_WEIGHTS: float = Field(0.1, validation_alias="MCP_SERVER_EMBEDDING_WEIGHTS")
    MCP_SERVER_POLLING_INTERVAL_MS: int = Field(5000, validation_alias="MCP_SERVER_POLLING_INTERVAL_MS")
    # Errori consecutivi tollerati nel loop di un server MCP prima di chiuderlo
    MCP_SERVER_MAX_LOOP_ERRORS: int = Field(10, validation_alias="MCP_SERVER_MAX_LOOP_ERRORS")
    MAX_RESULT_TOKENS: int = Field(5000, validation_alias="MAX_RESULT_TOKENS")
    DESCRIBE_IMAGES: bool = Field(True, validation_alias="DESCRIBE_IMAGES")
    # execute_tool avvia automaticamente il server se e' fermo (riduce i tentativi falliti)
    MCP_TOOL_AUTOSTART: bool = Field(True, validation_alias="MCP_TOOL_AUTOSTART")
    
