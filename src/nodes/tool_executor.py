import os
import asyncio
import yaml
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.messages import ToolMessage
from src.state import AgentState

async def call_mcp_tool(server_name, tool_name, tool_args):
    # Load config to find the server
    config_path = "config/mcp_config.yaml"
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    
    server_config = next((s for s in config['mcp_servers'] if s['name'] == server_name), None)
    if not server_config:
        return f"Server {server_name} not configured."

    server_params = StdioServerParameters(
        command=server_config['command'],
        args=server_config['args'],
        env={**os.environ, **server_config.get('env', {})}
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, tool_args)
            return result.content

def _run_async_tool(server_name, tool_name, tool_args):
    """Safely run async MCP tool from sync context"""
    try:
        # Try to get the current running loop (in async context like FastAPI)
        loop = asyncio.get_running_loop()
        # If we're here, we're in an async context but in a sync function
        # This creates a deadlock risk, so we need to handle it differently
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(
                asyncio.run,
                call_mcp_tool(server_name, tool_name, tool_args)
            )
            return future.result()
    except RuntimeError:
        # No running loop, safe to use asyncio.run()
        return asyncio.run(call_mcp_tool(server_name, tool_name, tool_args))

from src.tools.redmine_tools import save_skill
from src.tools.schedule_tools import manage_schedule

# Map of tool names to actual tool functions
BUILTIN_TOOLS = {
    "save_skill": save_skill,
    "manage_schedule": manage_schedule
}

def tool_executor_node(state: AgentState):
    tool_calls = state.get("tool_calls", [])
    results = []
    messages = []
    
    for call in tool_calls:
        tool_name = call["name"]
        tool_args = call["args"]
        
        try:
            if tool_name in BUILTIN_TOOLS:
                # Execute built-in tool
                content = BUILTIN_TOOLS[tool_name].invoke(tool_args)
            else:
                # Execute MCP tool (Assume Redmine for everything else or extend as needed)
                # Note: The tool names should match the MCP tool names
                content = _run_async_tool("redmine-mcp", tool_name, tool_args)
            
            results.append(content)
            messages.append(ToolMessage(content=str(content), tool_call_id=call["id"]))
        except Exception as e:
            error_msg = f"Error calling tool {tool_name}: {e}"
            results.append(error_msg)
            messages.append(ToolMessage(content=error_msg, tool_call_id=call["id"]))
            
    return {"tool_results": results, "messages": messages, "tool_calls": []}

