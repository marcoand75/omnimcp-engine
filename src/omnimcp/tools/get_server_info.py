from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent

from ..mcp_engine import MCPEngine


class GetServerInfoTool:
    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine

    async def __call__(self, server_name: str) -> ToolResult:
        return await self.get_server_info(server_name)

    async def get_server_info(self, server_name: str) -> ToolResult:
        try:
            server_info = await self.mcp_engine.index_service.get_server(server_name)

            if server_info is None:
                return ToolResult(
                    content=[TextContent(type="text", text=f"Server '{server_name}' not found in index")]
                )

            info_text = f"Server: {server_name}\n"
            info_text += f"Title: {server_info.get('title')}\n"
            info_text += f"Tools: {server_info.get('nb_tools')}\n"
            info_text += f"Runtime state: {self.mcp_engine.get_server_state(server_name)}\n"
            blocked = self.mcp_engine.get_blocked_tools(server_name) or []
            info_text += f"Blocked tools: {', '.join(blocked) if blocked else 'none'}\n"
            info_text += f"Ignored: {self.mcp_engine.is_server_ignored(server_name)}\n"
            hints = self.mcp_engine.get_server_hints(server_name) or []
            if hints:
                info_text += f"Hints: {', '.join(hints)}\n"
            info_text += f"\nSummary: {server_info.get('summary')}\n\n"

            info_text += "Capabilities:\n"
            for cap in server_info.get("capabilities") or []:
                info_text += f"• {cap}\n"

            info_text += "\nLimitations:\n"
            for lim in server_info.get("limitations") or []:
                info_text += f"• {lim}\n"

            guidance = "Next steps:\n"
            guidance += f"• Use list_server_tools('{server_name}') to see available tools\n"
            guidance += f"• Use get_tool_details('{server_name}', 'tool_name') for the input schema\n"
            guidance += "• execute_tool starts the server automatically if it is not running"

            return ToolResult(
                content=[
                    TextContent(type="text", text=info_text),
                    TextContent(type="text", text=guidance),
                ]
            )

        except Exception as e:
            return ToolResult(
                content=[TextContent(type="text", text=f"Failed to get server info: {str(e)}")]
            )
