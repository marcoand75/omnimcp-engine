import logging
from click.testing import CliRunner

from omnimcp import cli
from omnimcp.log import ColorFormatter, print_startup_banner
from omnimcp.settings import ApiKeysSettings
from omnimcp.types import McpServersConfig, McpStartupConfig


def test_color_formatter_aligns_with_and_without_color():
    plain_fmt = ColorFormatter("%(levelname)s | %(message)s", use_color=False)
    color_fmt = ColorFormatter("%(levelname)s | %(message)s", use_color=True)

    rec = logging.LogRecord("omnimcp", logging.INFO, "", 1, "hello", (), None)
    assert plain_fmt.format(rec) == "INFO     | hello"

    colored = color_fmt.format(rec)
    assert "\033[32mINFO    \033[0m | hello" == colored
    assert rec.levelname == "INFO"


def test_startup_banner_writes_only_to_stderr(capsys):
    settings = ApiKeysSettings(
        CONFIG_PATH="mcp-servers.example.json",
        TOOL_OFFLOADED_DATA_PATH="./offload",
        QDRANT_DATA_PATH=":memory:",
    )
    cfg = McpServersConfig(mcpServers={"fs": McpStartupConfig(command="npx")})
    print_startup_banner("serve", settings, cfg)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "OmniMCP Engine" in captured.err
    assert "SERVE" in captured.err


def test_cli_help_version_and_missing_config(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    runner = CliRunner()

    res_help = runner.invoke(cli, ["--help"])
    assert res_help.exit_code == 0
    assert "index" in res_help.output
    assert "serve" in res_help.output

    res_ver = runner.invoke(cli, ["--version"])
    assert res_ver.exit_code == 0
    assert "omnimcp" in res_ver.output

    res_err = runner.invoke(cli, ["index"])
    assert res_err.exit_code != 0
    assert "Invalid OmniMCP configuration" in res_err.output
