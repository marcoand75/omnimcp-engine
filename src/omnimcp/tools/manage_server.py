from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent

from ..mcp_engine import MCPEngine

class ManageServerTool:
    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine

    async def __call__(self, server_name: str, action: str) -> ToolResult:
        return await self.manage_server(server_name, action)

    async def manage_server(self, server_name: str, action: str) -> ToolResult:
        try:
            if self.mcp_engine.is_server_ignored(server_name):
                return ToolResult(
                    content=[TextContent(type="text", text=f"Error: Server '{server_name}' is ignored and cannot be accessed")]
                )

            match action:
                case "start":
                    success, message = await self.mcp_engine.start_mcp_server(server_name)
                case "shutdown":
                    success, message = await self.mcp_engine.shutdown_mcp_server(server_name)
                case _:
                    return ToolResult(
                        content=[TextContent(type="text", text=f"Invalid action: {action}. Use 'start' or 'shutdown'.")]
                    )

            state = self.mcp_engine.get_server_state(server_name)
            result_text = (
                f"Server '{server_name}' {action} {'successful' if success else 'failed'}\n"
                f"state: {state}\n"
                f"message: {message}"
            )

            guidance = "Next steps:\n"
            if action == "start" and success:
                guidance += f"• Server is ready for tool execution (state={state})\n"
                guidance += f"• Use list_server_tools('{server_name}') to browse available tools\n"
                guidance += f"• Use execute_tool('{server_name}', 'tool_name', arguments) to run tools"
            elif action == "shutdown" and success:
                guidance += f"• Server session has been terminated (state={state})\n"
                guidance += f"• Use manage_server('{server_name}', 'start') to restart when needed"
            else:
                guidance += "• Check the server configuration in mcp-servers.json\n"
                guidance += "• Verify the command/args and any required environment variables\n"
                guidance += f"• Server reported state: {state}"

            return ToolResult(
                content=[
                    TextContent(type="text", text=result_text),
                    TextContent(type="text", text=guidance)
                ]
            )

        except Exception as e:
            return ToolResult(
                content=[TextContent(type="text", text=f"Server management failed: {str(e)}")]
            )