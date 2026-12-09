import json
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent

from ..mcp_engine import MCPEngine

class GetToolDetailsTool:
    def __init__(self, mcp_engine: MCPEngine):
        self.mcp_engine = mcp_engine

    async def __call__(self, tool_name: str, server_name: str) -> ToolResult:
        return await self.get_tool_details(tool_name, server_name)

    async def get_tool_details(self, tool_name: str, server_name: str) -> ToolResult:
        try:
            if self.mcp_engine.is_server_ignored(server_name):
                return ToolResult(
                    content=[TextContent(type="text", text=f"Error: Server '{server_name}' is ignored and cannot be accessed")]
                )

            tool_info = await self.mcp_engine.index_service.get_tool(
                server_name=server_name,
                tool_name=tool_name
            )

            if tool_info is None:
                return ToolResult(
                    content=[TextContent(type="text", text=f"Tool '{tool_name}' not found on server '{server_name}'")]
                )

            is_blocked = self.mcp_engine.is_tool_blocked(server_name, tool_name)
            state = self.mcp_engine.get_server_state(server_name)
            schema = tool_info.get('tool_schema') or {}
            required = schema.get('required', []) if isinstance(schema, dict) else []
            properties = schema.get('properties', {}) if isinstance(schema, dict) else {}

            details = f"Tool: {tool_name} (server: {server_name})\n"
            details += f"Server state: {state}\n"
            if is_blocked:
                details += "⚠️ WARNING: This tool is BLOCKED and cannot be executed.\n"
            details += f"\nDescription: {tool_info.get('tool_description', 'No description available')}\n\n"
            details += f"Input schema:\n{json.dumps(schema, indent=2)}\n"
            if required:
                details += f"\nRequired arguments: {', '.join(required)}\n"
                details += "Argument types:\n"
                for name in required:
                    field = properties.get(name, {}) if isinstance(properties, dict) else {}
                    details += f"  • {name}: {field.get('type', 'any')}\n"
            else:
                details += "\nRequired arguments: none\n"
            details += f"\nTitle: {tool_info.get('title', '-')}\n"
            details += f"Summary: {tool_info.get('summary', '-')}\n"

            guidance = "IMPORTANT: provide exactly the required arguments, with these types.\n\n"
            if is_blocked:
                guidance = "⚠️ This tool is blocked and will fail if you try to execute it.\n\n"
            else:
                guidance += "Next steps:\n"
                guidance += f"Execute: execute_tool(server_name='{server_name}', tool_name='{tool_name}', arguments={{...}})\n"
                guidance += "The server is started automatically by execute_tool if needed.\n"
                guidance += "For long running tools, use in_background=true and poll_task_result(task_id=...)."

            return ToolResult(
                content=[
                    TextContent(type="text", text=details),
                    TextContent(type="text", text=guidance)
                ]
            )

        except Exception as e:
            return ToolResult(
                content=[TextContent(type="text", text=f"Failed to get tool details: {str(e)}")]
            )