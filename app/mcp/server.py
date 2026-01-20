"""MCP server implementation using the mcp library."""

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from app.mcp.tools import TOOL_DEFINITIONS, TOOL_HANDLERS


def create_mcp_server() -> Server:
    """Create and configure the MCP server."""
    server = Server("pmp-audio-separation")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        """Return list of available tools."""
        return [
            Tool(
                name=tool_def["name"],
                description=tool_def["description"],
                inputSchema=tool_def["inputSchema"]
            )
            for tool_def in TOOL_DEFINITIONS
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict) -> list[TextContent]:
        """Handle tool invocation."""
        if name not in TOOL_HANDLERS:
            return [TextContent(
                type="text",
                text=f"Unknown tool: {name}"
            )]

        handler = TOOL_HANDLERS[name]

        try:
            result = handler(**arguments)

            # Format result as text
            import json
            result_text = json.dumps(result, indent=2, ensure_ascii=False)

            return [TextContent(
                type="text",
                text=result_text
            )]

        except Exception as e:
            import traceback
            error_text = f"Error executing {name}: {str(e)}\n{traceback.format_exc()}"
            return [TextContent(
                type="text",
                text=error_text
            )]

    return server


async def run_server():
    """Run the MCP server over stdio."""
    server = create_mcp_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )
