import os
import time
from collections import defaultdict
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.messages import ToolMessage
from src.logger import get_logger
from src.state import AgentState
from src.tools.redmine_tools import save_skill
from src.tools.schedule_tools import manage_schedule
from src.nodes.mcp_loader import _load_mcp_config
from src.credential_manager import credential_manager
from src.tracer import log_tool_execution

logger = get_logger("tool_executor")

BUILTIN_TOOLS = {
    "save_skill": save_skill,
    "manage_schedule": manage_schedule,
}

# 프로세스 레벨 MCP 세션 캐시: server_name → (AsyncExitStack, ClientSession)
_session_pool: dict[str, tuple[AsyncExitStack, ClientSession]] = {}


async def _get_session(server_name: str, server_config: dict) -> ClientSession | None:
    """캐시된 세션을 반환하거나 새로 연결한다."""
    if server_name in _session_pool:
        return _session_pool[server_name][1]
    params = StdioServerParameters(
        command=server_config["command"],
        args=server_config.get("args", []),
        env=credential_manager.build_server_env(server_config),
    )
    stack = AsyncExitStack()
    try:
        read, write = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        _session_pool[server_name] = (stack, session)
        logger.info("[tool_executor] session opened: %s", server_name)
        return session
    except Exception as e:
        await stack.aclose()
        logger.warning("[tool_executor] connect failed '%s': %s", server_name, e)
        return None


async def _invalidate_session(server_name: str) -> None:
    """캐시에서 세션을 제거하고 리소스를 정리한다."""
    entry = _session_pool.pop(server_name, None)
    if entry:
        stack, _ = entry
        try:
            await stack.aclose()
        except Exception:
            pass
        logger.debug("[tool_executor] session closed: %s", server_name)


def _coerce_args(tool_name: str, args: dict) -> dict:
    """LLM이 잘못된 타입으로 전달하는 인자를 MCP 스키마에 맞게 변환한다."""
    # 네임스페이스 접두어 제거 후 원래 도구명으로 검사 (예: redmine_mcp__issues_update → issues_update)
    base = tool_name.split("__", 1)[-1]
    args = dict(args)
    # redmine-mcp: *_update / *_get / *_delete 계열은 id를 string으로 요구
    if base.endswith(("_update", "_get", "_delete")) and "id" in args:
        args["id"] = str(args["id"])
    # memory-mcp: add_observations의 contents는 배열이어야 함
    if base == "add_observations" and "observations" in args:
        fixed = []
        for obs in args["observations"]:
            if isinstance(obs.get("contents"), str):
                obs = {**obs, "contents": [obs["contents"]]}
            fixed.append(obs)
        args["observations"] = fixed
    return args


async def _run_server_batch(
    server_name: str, calls: list[tuple[int, str, dict]]
) -> list[tuple[int, str, str]]:
    """캐시된 세션에서 같은 서버의 tool call을 순서대로 실행한다.

    세션이 끊겼으면 1회 재연결 후 실패한 call을 재시도한다.
    Returns: [(원본_인덱스, tool_name, result_or_error_str), ...]
    """
    servers = _load_mcp_config()
    server_config = servers.get(server_name)
    if not server_config:
        return [
            (idx, name, f"MCP server '{server_name}' not found in config/mcp.json")
            for idx, name, _ in calls
        ]

    session = await _get_session(server_name, server_config)
    output: list[tuple[int, str, str]] = []

    for idx, tool_name, tool_args in calls:
        mcp_name = tool_name.split("__", 1)[-1]
        if session is None:
            output.append((idx, tool_name, f"Error connecting to server '{server_name}'"))
            continue
        try:
            result = await session.call_tool(mcp_name, tool_args)
            text_parts = [
                item.text if hasattr(item, "text") else str(item)
                for item in (result.content or [])
            ]
            content_text = "\n".join(text_parts)
            if getattr(result, "isError", False):
                output.append((idx, tool_name, f"Error: {content_text or 'Tool returned error'}"))
            else:
                output.append((idx, tool_name, content_text))
        except Exception as e:
            cause: BaseException = e
            while getattr(cause, "exceptions", None):
                cause = cause.exceptions[0]
            # 세션 오류로 판단 → 캐시 무효화 후 1회 재연결
            logger.warning("[tool_executor] '%s' session error, reconnecting: %s", server_name, cause)
            await _invalidate_session(server_name)
            session = await _get_session(server_name, server_config)
            if session is None:
                output.append((idx, tool_name, f"Error calling tool '{tool_name}': {cause}"))
                continue
            try:
                result = await session.call_tool(mcp_name, tool_args)
                text_parts = [
                    item.text if hasattr(item, "text") else str(item)
                    for item in (result.content or [])
                ]
                content_text = "\n".join(text_parts)
                if getattr(result, "isError", False):
                    output.append((idx, tool_name, f"Error: {content_text or 'Tool returned error'}"))
                else:
                    output.append((idx, tool_name, content_text))
            except Exception as e2:
                cause2: BaseException = e2
                while getattr(cause2, "exceptions", None):
                    cause2 = cause2.exceptions[0]
                output.append((idx, tool_name, f"Error calling tool '{tool_name}': {cause2}"))

    return output


async def tool_executor_node(state: AgentState) -> dict:
    tool_calls = state.get("tool_calls", [])
    tool_registry = state.get("tool_registry") or {}
    forbidden_tools = set(state.get("forbidden_tools") or [])

    indexed_results: dict[int, str] = {}
    # server_name → [(원본_인덱스, tool_name, coerced_args)]
    server_batches: dict[str, list[tuple[int, str, dict]]] = defaultdict(list)

    for i, call in enumerate(tool_calls):
        tool_name = call["name"]
        base = tool_name.split("__", 1)[-1]
        tool_args = _coerce_args(tool_name, call["args"])
        logger.debug("[tool_executor] %s args=%s", tool_name, tool_args)

        # 활성 스킬 policy에서 금지된 도구 실행 차단
        if tool_name in forbidden_tools or base in forbidden_tools:
            logger.warning("[tool_executor] %s → blocked by skill policy (forbidden_tools)", tool_name)
            indexed_results[i] = f"Error: tool '{tool_name}' is forbidden by active skill policy"
            continue

        if tool_name in BUILTIN_TOOLS:
            t0 = time.monotonic()
            try:
                content = BUILTIN_TOOLS[tool_name].invoke(tool_args)
                elapsed = (time.monotonic() - t0) * 1000
                logger.info("[tool_executor] %s → ok (builtin)", tool_name)
                log_tool_execution(tool_name, elapsed, ok=True)
                indexed_results[i] = str(content)
            except Exception as e:
                elapsed = (time.monotonic() - t0) * 1000
                logger.warning("[tool_executor] %s → error: %s", tool_name, e)
                log_tool_execution(tool_name, elapsed, ok=False)
                indexed_results[i] = f"Error calling tool '{tool_name}': {e}"
        else:
            server_name = tool_registry.get(tool_name)
            if server_name is None:
                logger.warning("[tool_executor] %s → not in tool_registry", tool_name)
                indexed_results[i] = f"Error: tool '{tool_name}' not found in tool_registry"
            else:
                server_batches[server_name].append((i, tool_name, tool_args))

    # 서버별로 단일 stdio 세션에서 일괄 실행
    for server_name, batch in server_batches.items():
        t_batch = time.monotonic()
        batch_results = await _run_server_batch(server_name, batch)
        for idx, tool_name, content in batch_results:
            ok = not content.startswith("Error")
            elapsed = (time.monotonic() - t_batch) * 1000
            if ok:
                logger.info("[tool_executor] %s → ok", tool_name)
            else:
                logger.warning("[tool_executor] %s → %s", tool_name, content[:120])
            log_tool_execution(tool_name, elapsed, ok=ok)
            indexed_results[idx] = content

    results = []
    messages = []
    for i, call in enumerate(tool_calls):
        content = indexed_results.get(i, f"Error: no result for call index {i}")
        results.append(content)
        messages.append(ToolMessage(content=str(content), tool_call_id=call["id"]))

    return {"tool_results": results, "messages": messages, "tool_calls": []}
