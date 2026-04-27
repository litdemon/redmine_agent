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


def _coerce_args(tool_name: str, args: dict) -> dict:
    """LLM이 잘못된 타입으로 전달하는 인자를 MCP 스키마에 맞게 변환한다."""
    args = dict(args)
    # redmine-mcp: *_update / *_get / *_delete 계열은 id를 string으로 요구
    if tool_name.endswith(("_update", "_get", "_delete")) and "id" in args:
        args["id"] = str(args["id"])
    # memory-mcp: add_observations의 contents는 배열이어야 함
    if tool_name == "add_observations" and "observations" in args:
        fixed = []
        for obs in args["observations"]:
            if isinstance(obs.get("contents"), str):
                obs = {**obs, "contents": [obs["contents"]]}
            fixed.append(obs)
        args["observations"] = fixed
    return args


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

            text_parts = []
            for item in (result.content or []):
                text_parts.append(item.text if hasattr(item, "text") else str(item))
            content_text = "\n".join(text_parts)

            if getattr(result, "isError", False):
                raise RuntimeError(content_text or "Tool returned error without message")

            return content_text


async def tool_executor_node(state: AgentState) -> dict:
    tool_calls = state.get("tool_calls", [])
    mcp_tools = state.get("mcp_tools") or []
    tool_to_server = {t["name"]: t["server"] for t in mcp_tools}

    results = []
    messages = []

    for call in tool_calls:
        tool_name = call["name"]
        tool_args = _coerce_args(tool_name, call["args"])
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
            # ExceptionGroup(Python 3.11+): anyio/TaskGroup이 중첩으로 실제 원인을 감쌈 → 재귀 벗기기
            cause: BaseException = e
            while getattr(cause, "exceptions", None):
                cause = cause.exceptions[0]
            logger.warning("[tool_executor] %s → error: %s | args=%s", tool_name, cause, tool_args)
            error_msg = f"Error calling tool '{tool_name}': {cause}"
            results.append(error_msg)
            messages.append(ToolMessage(content=error_msg, tool_call_id=call["id"]))

    return {"tool_results": results, "messages": messages, "tool_calls": []}
