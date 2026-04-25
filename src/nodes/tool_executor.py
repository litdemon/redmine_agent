import json
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.messages import ToolMessage
from src.logger import get_logger
from src.state import AgentState
from src.tools.redmine_tools import save_skill
from src.tools.schedule_tools import manage_schedule

logger = get_logger("tool_executor")

BUILTIN_TOOLS = {
    "save_skill": save_skill,
    "manage_schedule": manage_schedule,
}


def _load_mcp_config() -> dict:
    config_path = ".mcp.json"
    if not os.path.exists(config_path):
        return {}
    with open(config_path) as f:
        return json.load(f).get("mcpServers", {})


async def _call_mcp_tool(server_name: str, tool_name: str, tool_args: dict) -> str:
    servers = _load_mcp_config()
    server_config = servers.get(server_name)
    if not server_config:
        raise ValueError(f"MCP server '{server_name}' not found in .mcp.json")

    env = {k: os.path.expandvars(v) for k, v in server_config.get("env", {}).items()}
    server_params = StdioServerParameters(
        command=server_config["command"],
        args=server_config.get("args", []),
        env={**os.environ, **env},
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, tool_args)
            return str(result.content)


async def tool_executor_node(state: AgentState) -> dict:
    tool_calls = state.get("tool_calls", [])
    mcp_tools = state.get("mcp_tools") or []
    tool_to_server = {t["name"]: t["server"] for t in mcp_tools}

    results = []
    messages = []

    for call in tool_calls:
        tool_name = call["name"]
        tool_args = call["args"]
        try:
            if tool_name in BUILTIN_TOOLS:
                content = BUILTIN_TOOLS[tool_name].invoke(tool_args)
            else:
                server_name = tool_to_server.get(tool_name, "redmine-mcp")
                content = await _call_mcp_tool(server_name, tool_name, tool_args)
            logger.info("[tool_executor] %s → ok", tool_name)
            logger.debug("[tool_executor] %s args=%s", tool_name, tool_args)
            results.append(content)
            messages.append(ToolMessage(content=str(content), tool_call_id=call["id"]))
        except Exception as e:
            logger.warning("[tool_executor] %s → error: %s", tool_name, e)
            error_msg = f"Error calling tool '{tool_name}': {e}"
            results.append(error_msg)
            messages.append(ToolMessage(content=error_msg, tool_call_id=call["id"]))

    return {"tool_results": results, "messages": messages, "tool_calls": []}
