import json
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent

from ..mcp_engine import MCPEngine


class ExecuteToolTool:
    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine

    async def __call__(
        self,
        server_name: str,
        tool_name: str,
        arguments: dict = None,
        timeout: float = 60,
        in_background: bool = False,
        priority: int = 1,
    ) -> ToolResult:
        return await self.execute_tool(server_name, tool_name, arguments, timeout, in_background, priority)

    async def execute_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments: dict = None,
        timeout: float = 60,
        in_background: bool = False,
        priority: int = 1,
    ) -> ToolResult:
        try:
            if self.mcp_engine.is_server_ignored(server_name):
                return ToolResult(
                    content=[TextContent(
                        type="text",
                        text=(
                            f"Error: server '{server_name}' is ignored in the configuration and cannot be accessed.\n"
                            "Remove 'ignore: true' from mcp-servers.json and re-index to enable it."
                        ),
                    )]
                )

            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError as exc:
                    return ToolResult(
                        content=[TextContent(
                            type="text",
                            text=(
                                f"Error: 'arguments' is not valid JSON ({exc}). "
                                'Pass a JSON object, e.g. {"path": "/path/to/file.txt"}.'
                            ),
                        )]
                    )

            result = await self.mcp_engine.execute_tool(
                server_name=server_name,
                tool_name=tool_name,
                arguments=arguments,
                timeout=timeout,
                in_background=in_background,
                priority=priority,
            )
            return ToolResult(content=result)
        except Exception as e:
            state = self.mcp_engine.get_server_state(server_name)
            return ToolResult(
                content=[TextContent(
                    type="text",
                    text=(
                        f"Execution failed: {str(e)}\n"
                        f"server_state: {state}\n"
                        "Hints: verify the server is not ignored, the tool is not blocked, "
                        "arguments match the schema (get_tool_details), and timeout is sufficient."
                    ),
                )]
            )
