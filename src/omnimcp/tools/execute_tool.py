import json
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent

from ..mcp_engine import MCPEngine

class ExecuteToolTool:
    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine

    async def __call__(self, server_name: str, tool_name: str, arguments: dict = None,
                      timeout: float = 60, in_background: bool = False, priority: int = 1) -> ToolResult:
        return await self.execute_tool(server_name, tool_name, arguments, timeout, in_background, priority)

    async def execute_tool(self, server_name: str, tool_name: str, arguments: dict = None,
                          timeout: float = 60, in_background: bool = False, priority: int = 1) -> ToolResult:
        try:
            if self.mcp_engine.is_server_ignored(server_name):
                return ToolResult(
                    content=[TextContent(type="text", text=(
                        f"Error: server '{server_name}' is ignored in the configuration and cannot be accessed.\n"
                        f"Rimuovi 'ignore: true' dal suo blocco e ri-indicizza per abilitarlo."
                    ))]
                )

            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError as exc:
                    return ToolResult(
                        content=[TextContent(type="text", text=(
                            f"Error: 'arguments' non è un JSON valido ({exc}). "
                            f"Passa un oggetto JSON, es. {{\"path\": \"C:\\\\file.txt\"}}."
                        ))]
                    )

            result = await self.mcp_engine.execute_tool(
                server_name=server_name,
                tool_name=tool_name,
                arguments=arguments,
                timeout=timeout,
                in_background=in_background,
                priority=priority
            )
            return ToolResult(content=result)
        except Exception as e:
            state = self.mcp_engine.get_server_state(server_name)
            return ToolResult(
                content=[TextContent(type="text", text=(
                    f"Execution failed: {str(e)}\n"
                    f"server_state: {state}\n"
                    f"Suggerimenti: verifica che il server non sia ignorato, che il tool non sia bloccato, "
                    f"che lo schema sia rispettato (get_tool_details) e che il timeout sia sufficiente."
                ))]
            )