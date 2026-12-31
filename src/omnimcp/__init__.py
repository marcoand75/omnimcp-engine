import asyncio
import os
import sys
from importlib.metadata import PackageNotFoundError, version
from typing import Callable

import click
from dotenv import load_dotenv
from pydantic import ValidationError

from omnimcp.log import logger, print_startup_banner
from omnimcp.mcp_engine import MCPEngine
from omnimcp.mcp_server import MCPServer
from omnimcp.settings import ApiKeysSettings
from omnimcp.utilities import load_mcp_config


def _package_version() -> str:
    try:
        return version("omnimcp")
    except PackageNotFoundError:
        return "0.3.0"


def _use_selector_event_loop() -> None:
    """Use WindowsSelectorEventLoopPolicy on Windows so pyzmq does not emit a RuntimeWarning.

    On Windows the default ProactorEventLoop lacks add_reader(), which causes pyzmq
    (via tornado) to spawn an extra selector thread and print a RuntimeWarning.
    """
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _load_env_files() -> None:
    """Load OmniMCP and optional per-MCP dotenv files into os.environ."""
    omn_env_file = os.getenv("OMNIMCP_ENV_FILE")
    if omn_env_file:
        load_dotenv(omn_env_file, override=True)
    else:
        load_dotenv()
    mcp_env_file = os.getenv("MCP_ENV_FILE")
    if mcp_env_file:
        load_dotenv(mcp_env_file, override=False)


def build_settings(**cli_overrides) -> ApiKeysSettings:
    """Build ApiKeysSettings with CLI overrides (non-None values take precedence)."""
    overrides = {k: v for k, v in cli_overrides.items() if v is not None}
    return ApiKeysSettings(**overrides)


def _common_options(func: Callable) -> Callable:
    """Attach shared configuration CLI options to index and serve commands."""
    options = [
        click.option("--config-path", "CONFIG_PATH", type=click.Path(exists=True, dir_okay=False, readable=True), default=None, envvar="CONFIG_PATH", help="Path to the MCP server configuration file."),
        click.option("--openai-api-key", "OPENAI_API_KEY", type=str, default=None, envvar="OPENAI_API_KEY", help="OpenAI or compatible API key."),
        click.option("--openai-base-url", "OPENAI_BASE_URL", type=str, default=None, envvar="OPENAI_BASE_URL", help="OpenAI-compatible base URL (e.g. https://my-server/v1). Leave empty for official OpenAI."),
        click.option("--qdrant-data-path", "QDRANT_DATA_PATH", type=str, default=None, envvar="QDRANT_DATA_PATH", help='Path to Qdrant local storage, or ":memory:" for in-memory.'),
        click.option("--qdrant-url", "QDRANT_URL", type=str, default=None, envvar="QDRANT_URL", help="URL for remote Qdrant server (Docker or Cloud)."),
        click.option("--qdrant-api-key", "QDRANT_API_KEY", type=str, default=None, envvar="QDRANT_API_KEY", help="API key for Qdrant Cloud authentication."),
        click.option("--tool-offloaded-data-path", "TOOL_OFFLOADED_DATA_PATH", type=str, default=None, envvar="TOOL_OFFLOADED_DATA_PATH", help="Path to tool offloaded data storage."),
        click.option("--descriptor-model-name", "DESCRIPTOR_MODEL_NAME", type=str, default=None, envvar="DESCRIPTOR_MODEL_NAME", help="Model for generating descriptions."),
        click.option("--embedding-model-name", "EMBEDDING_MODEL_NAME", type=str, default=None, envvar="EMBEDDING_MODEL_NAME", help="Model for embeddings."),
        click.option("--vision-model-name", "VISION_MODEL_NAME", type=str, default=None, envvar="VISION_MODEL_NAME", help="Model for vision/image description."),
        click.option("--dimensions", "DIMENSIONS", type=int, default=None, envvar="DIMENSIONS", help="Embedding dimensions."),
        click.option("--index-name", "INDEX_NAME", type=str, default=None, envvar="INDEX_NAME", help="Name of the vector index."),
        click.option("--max-result-tokens", "MAX_RESULT_TOKENS", type=int, default=None, envvar="MAX_RESULT_TOKENS", help="Max tokens before chunking results."),
        click.option("--describe-images/--no-describe-images", "DESCRIBE_IMAGES", default=None, envvar="DESCRIBE_IMAGES", help="Use vision to describe images."),
    ]
    for opt in reversed(options):
        func = opt(func)
    return func


def _prepare_runtime(kwargs: dict):
    """Load env files, validate settings, and load mcp-servers.json with clean CLI errors."""
    _load_env_files()
    try:
        settings = build_settings(**kwargs)
        mcp_config = load_mcp_config(settings.CONFIG_PATH)
    except ValidationError as exc:
        raise click.ClickException(f"Invalid OmniMCP configuration:\n{exc}") from exc
    except FileNotFoundError as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:
        raise click.ClickException(f"Failed to load configuration: {exc}") from exc
    return settings, mcp_config


@click.group()
@click.version_option(version=_package_version(), prog_name="omnimcp")
def cli():
    """OmniMCP - Semantic router for MCP ecosystems."""


@cli.command()
@_common_options
def index(**kwargs) -> None:
    """Index MCP servers for semantic search."""
    settings, mcp_config = _prepare_runtime(kwargs)
    print_startup_banner("index", settings, mcp_config)

    async def async_index():
        logger.info("Starting indexing...")
        async with MCPEngine(
            api_keys_settings=settings,
            mcp_config=mcp_config,
            mode="index",
        ) as mcp_engine:
            await mcp_engine.index_mcp_servers()
        logger.info("Indexing completed.")

    _use_selector_event_loop()
    asyncio.run(async_index())


@cli.command()
@click.option("--transport", "TRANSPORT", type=click.Choice(["stdio", "http"]), default=None, envvar="TRANSPORT", help="Transport method.")
@click.option("--host", "HOST", type=str, default=None, envvar="HOST", help="Host for HTTP transport.")
@click.option("--port", "PORT", type=int, default=None, envvar="PORT", help="Port for HTTP transport.")
@click.option("--skip-index", "skip_index", is_flag=True, default=False, help="Start immediately using existing index without re-indexing missing servers.")
@_common_options
def serve(skip_index: bool = False, **kwargs) -> None:
    """Index (if needed) and start the MCP server."""
    settings, mcp_config = _prepare_runtime(kwargs)
    print_startup_banner("serve", settings, mcp_config)

    async def async_serve():
        async with MCPEngine(
            api_keys_settings=settings,
            mcp_config=mcp_config,
            mode="serve",
        ) as mcp_engine:
            should_skip = skip_index or settings.SKIP_INDEX_ON_SERVE
            if should_skip:
                existing = await mcp_engine.index_service.nb_servers(
                    ignore_servers=mcp_engine.list_servers_to_ignore()
                )
                if existing > 0:
                    logger.info(f"Skipping startup indexing (--skip-index): serving {existing} already-indexed servers immediately.")
                else:
                    logger.info("No indexed servers found yet: running initial indexing.")
                    await mcp_engine.index_mcp_servers(respect_cooldown=True)
            else:
                await mcp_engine.index_mcp_servers(respect_cooldown=True)
            mcp_server = MCPServer(mcp_engine=mcp_engine)
            await mcp_server.run_server(
                transport=settings.TRANSPORT,
                host=settings.HOST,
                port=settings.PORT,
            )

    _use_selector_event_loop()
    asyncio.run(async_serve())


def main():
    _load_env_files()
    cli()
