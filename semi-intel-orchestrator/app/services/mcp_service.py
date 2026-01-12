import asyncio
from typing import List, Dict, Any, Optional
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.sse import sse_client
from app.core.config import settings
import structlog

logger = structlog.get_logger()

class MCPToolManager:
    """
    Enterprise MCP Client.
    Manages persistent SSE connections to multiple MCP sidecars.
    """
    def __init__(self):
        self.server_urls = {
            "drive": "http://mcp-drive:8000/sse",
            "rag": "http://mcp-rag:8000/sse",
            "fireflies": "http://mcp-fireflies:8000/sse",  
            "hubspot": "http://mcp-hubspot:8000/sse"     
        }
        self.sessions: Dict[str, ClientSession] = {}
        self.exit_stack = AsyncExitStack()
        self._initialized = False

    async def initialize(self):
        """
        Establishes live SSE connections to all configured servers.
        Call this on App Startup.
        """
        if self._initialized:
            return

        logger.info("mcp_initializing_connections")
        
        for name, url in self.server_urls.items():
            try:
                # 1. Connect via SSE
                # We use AsyncExitStack to keep these context managers open
                # for the lifetime of the application.
                streams = await self.exit_stack.enter_async_context(sse_client(url))
                
                # 2. Create Session
                session = await self.exit_stack.enter_async_context(
                    ClientSession(streams[0], streams[1])
                )
                
                # 3. Initialize Handshake
                await session.initialize()
                self.sessions[name] = session
                logger.info("mcp_connected", server=name)
                
            except Exception as e:
                # In prod, we might want to continue even if one fails
                logger.error("mcp_connection_failed", server=name, error=str(e))

        self._initialized = True

    async def shutdown(self):
        """Cleanup connections on App Shutdown"""
        await self.exit_stack.aclose()
        self._initialized = False

    async def get_available_tools(self) -> List[Dict[str, Any]]:
        """
        Dynamically list tools from all active sessions.
        """
        if not self._initialized:
            await self.initialize()

        all_tools = []
        for server_name, session in self.sessions.items():
            try:
                result = await session.list_tools()
                # Map internal MCP Tool structure to Anthropic Schema
                for tool in result.tools:
                    all_tools.append({
                        "name": tool.name,
                        "description": tool.description,
                        "input_schema": tool.inputSchema
                    })
            except Exception as e:
                logger.error("mcp_list_tools_failed", server=server_name, error=str(e))
        
        return all_tools

    async def execute_tool(self, tool_name: str, tool_args: Dict[str, Any]) -> Any:
        """
        Finds which server owns the tool and executes it via the open session.
        """
        # 1. Discovery: Find who owns this tool
        target_session = None
        for name, session in self.sessions.items():
            # Optimization: Cache tool ownership in a real enterprise app
            tools = await session.list_tools()
            if any(t.name == tool_name for t in tools.tools):
                target_session = session
                break
        
        if not target_session:
            raise ValueError(f"Tool {tool_name} not found on any connected MCP server.")

        # 2. Execution
        logger.info("mcp_executing", tool=tool_name)
        result = await target_session.call_tool(tool_name, arguments=tool_args)
        
        # 3. Format Output (MCP returns a complex object, we need text)
        # Usually result.content is a list of TextContent or ImageContent
        output_text = []
        if hasattr(result, 'content'):
            for item in result.content:
                if hasattr(item, 'text'):
                    output_text.append(item.text)
        
        return "\n".join(output_text) if output_text else "Tool executed with no text output."