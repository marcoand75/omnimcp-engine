from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent

from ..mcp_engine import MCPEngine

class ListRunningServersTool:
    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine

    async def __call__(self) -> ToolResult:
        return await self.list_running_servers()

    async def list_running_servers(self) -> ToolResult:
        try:
            running_servers = self.mcp_engine.list_running_servers()
            states = self.mcp_engine.server_states()

            if not running_servers:
                result_text = "No MCP servers are currently running."
            else:
                result_text = f"Active MCP servers ({len(running_servers)} running):\n\n"
                for server in running_servers:
                    result_text += f"• {server} (state: {states.get(server, 'unknown')})\n"

            guidance = "Next steps:\n"
            guidance += "• Use manage_server(server_name, 'start') to start a server\n"
            guidance += "• execute_tool() starts the server automatically if needed\n"

            return ToolResult(
                content=[
                    TextContent(type="text", text=result_text),
                    TextContent(type="text", text=guidance)
                ]
            )
        except Exception as e:
            return ToolResult(
                content=[TextContent(type="text", text=f"Failed to list running servers: {str(e)}")]
            )