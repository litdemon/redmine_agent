# STATUS: MVP — MCP 도구 목록을 실제로 LLM에 바인딩하지 않습니다.
# 현재 동작: 활성화된 서버 이름만 active_skills 문자열로 추가
# TODO: fetch_mcp_tools()를 동기 컨텍스트에서 호출하고,
#       반환된 도구 스키마를 llm_node의 bind_tools()에 전달해야 합니다.

import yaml
import os
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from src.state import AgentState

async def fetch_mcp_tools(server_config):
    server_params = StdioServerParameters(
        command=server_config['command'],
        args=server_config['args'],
        env={**os.environ, **server_config.get('env', {})}
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            return tools

def mcp_loader_node(state: AgentState):
    config_path = "config/mcp_config.yaml"
    if not os.path.exists(config_path):
        return {}
        
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
        
    mcp_servers = config.get("mcp_servers", [])
    enabled_servers = [s for s in mcp_servers if s.get("enabled")]
    
    all_tools = []
    # Note: In a production LangGraph, you'd handle async differently.
    # For now, we simulate the tool discovery.
    for server in enabled_servers:
        # Simplified: In reality, you'd store tool definitions for the LLM to see
        all_tools.append(f"Loaded tools from {server['name']}")
    
    return {"active_skills": state.get("active_skills", []) + all_tools}
