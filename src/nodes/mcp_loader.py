import json
import os
from typing import Any
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from src.logger import get_logger
from src.state import AgentState

logger = get_logger("mcp_loader")

_tools_cache: list[dict] | None = None
_registry_cache: dict[str, str] | None = None
_definitions_cache: dict[str, Any] | None = None
_mapping_cache: dict[str, str] | None = None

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
    path = "config/mcp.json"
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f).get("mcpServers", {})


def _make_namespaced_name(server_name: str, tool_name: str) -> str:
    """서버명을 접두어로 붙인 네임스페이스 도구명을 반환한다. (예: redmine_mcp__issues_list)"""
    prefix = server_name.replace("-", "_")
    return f"{prefix}__{tool_name}"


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
                    "name": _make_namespaced_name(server_name, tool.name),
                    "original_name": tool.name,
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


def _build_registry(tools: list[dict]) -> tuple[dict[str, str], dict[str, Any], dict[str, str]]:
    registry: dict[str, str] = {}
    definitions: dict[str, Any] = {}
    mapping: dict[str, str] = {}
    duplicates: list[str] = []
    for t in tools:
        name = t["name"]  # already namespaced: server__tool_name
        if name in registry:
            duplicates.append(f"{name!r}  (servers: {registry[name]!r} vs {t['server']!r})")
        else:
            registry[name] = t["server"]
            definitions[name] = {"description": t["description"], "input_schema": t["input_schema"]}
            mapping[name] = name
    if duplicates:
        raise RuntimeError(
            "[mcp_loader] Duplicate namespaced tool names — fix server names in config/mcp.json "
            "so each server produces unique prefixes:\n" + "\n".join(f"  • {d}" for d in duplicates)
        )
    return registry, definitions, mapping


async def preload_tools() -> None:
    """서버 시작 시 MCP 도구를 미리 로드·캐싱한다."""
    global _tools_cache, _registry_cache, _definitions_cache, _mapping_cache
    if _tools_cache is not None:
        return
    _tools_cache = await _load_all_tools()
    _registry_cache, _definitions_cache, _mapping_cache = _build_registry(_tools_cache)
    logger.info("[mcp_loader] preloaded %d tools at startup", len(_tools_cache))


async def mcp_loader_node(state: AgentState) -> dict:
    global _tools_cache, _registry_cache, _definitions_cache, _mapping_cache
    cached = _tools_cache is not None
    if _tools_cache is None:
        _tools_cache = await _load_all_tools()
    if _registry_cache is None:
        _registry_cache, _definitions_cache, _mapping_cache = _build_registry(_tools_cache)
    logger.info("[mcp_loader] %d tools (%s)", len(_tools_cache), "cached" if cached else "loaded")
    return {
        "mcp_tools": _tools_cache,
        "tool_registry": _registry_cache,
        "tool_definitions": _definitions_cache,
        "tool_mapping": _mapping_cache,
    }
