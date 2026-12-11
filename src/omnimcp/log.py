import logging
import os
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .settings import ApiKeysSettings
    from .types import McpServersConfig


def _supports_color() -> bool:
    """Return True when stderr is an interactive terminal and NO_COLOR is unset."""
    if os.environ.get("NO_COLOR") is not None:
        return False
    force = os.environ.get("FORCE_COLOR")
    if force and force != "0":
        return True
    stream = getattr(sys, "stderr", None)
    return bool(stream and hasattr(stream, "isatty") and stream.isatty())


class ColorFormatter(logging.Formatter):
    """Formatter with aligned severity badges and optional ANSI colors for stderr."""

    COLORS = {
        "DEBUG": "\033[36m",     # Cyan
        "INFO": "\033[32m",      # Green
        "WARNING": "\033[33m",   # Yellow
        "ERROR": "\033[31m",     # Red
        "CRITICAL": "\033[35m",  # Magenta
    }
    RESET = "\033[0m"

    def __init__(self, fmt: str, datefmt: str | None = None, use_color: bool | None = None):
        super().__init__(fmt=fmt, datefmt=datefmt)
        self.use_color = _supports_color() if use_color is None else use_color

    def format(self, record: logging.LogRecord) -> str:
        original_levelname = record.levelname
        padded = f"{original_levelname:<8}"
        if self.use_color:
            color = self.COLORS.get(original_levelname, "")
            record.levelname = f"{color}{padded}{self.RESET}" if color else padded
        else:
            record.levelname = padded
        try:
            return super().format(record)
        finally:
            record.levelname = original_levelname


def print_startup_banner(
    mode: str,
    settings: "ApiKeysSettings",
    mcp_config: "McpServersConfig",
) -> None:
    """Print a compact, stderr-safe startup summary (never writes to stdout)."""
    qdrant_target = (
        settings.QDRANT_URL
        if settings.QDRANT_URL
        else (":memory:" if settings.QDRANT_DATA_PATH == ":memory:" else settings.QDRANT_DATA_PATH)
    )
    endpoint_target = settings.OPENAI_BASE_URL or "https://api.openai.com/v1"
    transport_line = (
        f"http://{settings.HOST}:{settings.PORT}/mcp"
        if settings.TRANSPORT == "http"
        else "stdio"
    )
    active_servers = sum(1 for s in mcp_config.mcpServers.values() if not s.ignore)
    ignored_servers = len(mcp_config.mcpServers) - active_servers

    rows = [
        ("Mode", mode.upper()),
        ("Transport", transport_line if mode == "serve" else "index-only"),
        ("Qdrant", str(qdrant_target)),
        ("LLM Endpoint", endpoint_target),
        ("Models", f"embed={settings.EMBEDDING_MODEL_NAME} | chat={settings.DESCRIPTOR_MODEL_NAME}"),
        ("Servers", f"{active_servers} active, {ignored_servers} ignored ({settings.CONFIG_PATH})"),
    ]
    label_width = max(len(label) for label, _ in rows)
    content_lines = [f"{label:<{label_width}} : {value}" for label, value in rows]
    inner_width = max(len("OmniMCP Engine"), *(len(line) for line in content_lines))

    use_color = _supports_color()
    accent = "\033[36m" if use_color else ""
    bold = "\033[1m" if use_color else ""
    reset = "\033[0m" if use_color else ""

    top = f"{accent}+-{'-' * inner_width}-+{reset}"
    header = f"{accent}|{reset} {bold}{'OmniMCP Engine':<{inner_width}}{reset} {accent}|{reset}"
    sep = f"{accent}+-{'-' * inner_width}-+{reset}"
    body = [f"{accent}|{reset} {line:<{inner_width}} {accent}|{reset}" for line in content_lines]
    bottom = f"{accent}+-{'-' * inner_width}-+{reset}"

    print("\n".join([top, header, sep, *body, bottom]), file=sys.stderr, flush=True)


handler = logging.StreamHandler(sys.stderr)
handler.setFormatter(ColorFormatter("%(asctime)s | %(levelname)s | %(message)s", datefmt="%H:%M:%S"))

logger = logging.getLogger("omnimcp")
logger.setLevel(logging.INFO)
logger.addHandler(handler)
logger.propagate = False

logging.getLogger("httpx").setLevel(logging.WARNING)
