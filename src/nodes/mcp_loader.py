import json
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from src.logger import get_logger
from src.state import AgentState

logger = get_logger("mcp_loader")

_tools_cache: list[dict] | None = None

# Google Gemini(langchain_google_genai)는 anyOf/oneOf를 지원하지 않고,
# enum 값은 문자열만 허용한다. MCP 스키마를 LLM-호환 형식으로 정규화한다.
_UNSUPPORTED_KEYS = {"$schema", "additionalProperties"}


def _sanitize_schema(obj: object) -> object:
    if isinstance(obj, dict):
        sanitized = {
            k: _sanitize_schema(v)
            for k, v in obj.items()
            if k not in _UNSUPPORTED_KEYS
        }

        # anyOf/oneOf: [{type: X}, {type: null}] → {type: X}
        # null 제외한 첫 번째 타입으로 평탄화 (Google Gemini 미지원)
        for poly_key in ("anyOf", "oneOf"):
            if poly_key in sanitized:
                non_null = [t for t in sanitized[poly_key] if t.get("type") != "null"]
                outer = {k: v for k, v in sanitized.items() if k != poly_key}
                sanitized = {**non_null[0], **outer} if non_null else outer
                break

        # enum 값 → 문자열, type → "string" 강제
        # Gemini는 enum을 STRING 타입에서만 허용하므로 type도 함께 교정한다.
        if "enum" in sanitized:
            sanitized["enum"] = [
                v if isinstance(v, str) else str(v) for v in sanitized["enum"]
            ]
            sanitized["type"] = "string"

        return sanitized
    if isinstance(obj, list):
        return [_sanitize_schema(item) for item in obj]
    return obj


def _load_mcp_config() -> dict:
    candidates = [".mcp.json", "config/mcp.json"]
    found = [p for p in candidates if os.path.exists(p)]

    if len(found) > 1:
        logger.warning(
            "MCP 설정 파일이 여러 개 감지되었습니다: %s — 하나로 통일해 주세요. "
            "현재는 %s 를 우선 사용합니다.",
            found,
            found[0],
        )

    if not found:
        return {}

    with open(found[0]) as f:
        return json.load(f).get("mcpServers", {})


async def _fetch_server_tools(server_name: str, server_config: dict) -> list[dict]:
    env = {k: os.path.expandvars(v) for k, v in server_config.get("env", {}).items()}
    server_params = StdioServerParameters(
        command=server_config["command"],
        args=server_config.get("args", []),
        env={**os.environ, **env},
    )
    tools = []
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            for tool in result.tools:
                tools.append({
                    "server": server_name,
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": _sanitize_schema(tool.inputSchema),
                })
    logger.debug("Loaded %d tools from MCP server '%s'", len(tools), server_name)
    return tools


async def _load_all_tools() -> list[dict]:
    servers = _load_mcp_config()
    all_tools: list[dict] = []
    for name, config in servers.items():
        try:
            tools = await _fetch_server_tools(name, config)
            all_tools.extend(tools)
        except Exception as e:
            logger.warning("Failed to load tools from MCP server '%s': %s", name, e)
    return all_tools


async def mcp_loader_node(state: AgentState) -> dict:
    global _tools_cache
    cached = _tools_cache is not None
    if _tools_cache is None:
        _tools_cache = await _load_all_tools()
    logger.info("[mcp_loader] %d tools (%s)", len(_tools_cache), "cached" if cached else "loaded")
    return {"mcp_tools": _tools_cache}
