import os
from langchain_anthropic import ChatAnthropic
from src.state import AgentState
from dotenv import load_dotenv

load_dotenv()

# Define the expected MCP tools for Redmine
# In a fully dynamic version, these would be loaded from mcp_loader_node
REDMINE_MCP_TOOLS = [
    {
        "name": "issues_list",
        "description": "List redmine issues with filters",
        "parameter_schema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "status_id": {"type": "string"}
            }
        }
    },
    {
        "name": "issues_create",
        "description": "Create a new redmine issue",
        "parameter_schema": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "subject": {"type": "string"},
                "description": {"type": "string"}
            },
            "required": ["project_id", "subject"]
        }
    },
    {
        "name": "issues_show",
        "description": "단일 Redmine 이슈의 상세 정보(제목, 설명, 상태, 담당자, 댓글)를 조회합니다.",
        "parameter_schema": {
            "type": "object",
            "properties": {
                "issue_id": {"type": "string", "description": "조회할 이슈 ID"}
            },
            "required": ["issue_id"]
        }
    },
    {
        "name": "issues_update",
        "description": "Redmine 이슈의 상태, 담당자, 우선순위, 진행률, 이력 코멘트 등을 수정합니다.",
        "parameter_schema": {
            "type": "object",
            "properties": {
                "issue_id":       {"type": "string", "description": "수정할 이슈 ID"},
                "status_id":      {"type": "string", "description": "1=신규 2=진행 4=검증 3=완료"},
                "assigned_to_id": {"type": "string", "description": "담당자 ID"},
                "priority_id":    {"type": "string", "description": "우선순위 ID"},
                "done_ratio":     {"type": "integer", "description": "진행률 (0~100)"},
                "notes":          {"type": "string", "description": "이력에 남길 코멘트"}
            },
            "required": ["issue_id"]
        }
    }
]

def load_system_prompt():
    prompt_path = "config/system_prompt.md"
    if os.path.exists(prompt_path):
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()
    return "You are a Redmine Task Management Agent. Use the provided MCP tools to interact with Redmine."

from src.factory.llm_factory import get_llm

def llm_node(state: AgentState):
    llm = get_llm()
    
    system_prompt = load_system_prompt()

    if state.get("rag_context"):
        system_prompt += f"\n\nContext:\n{state['rag_context']}"
    
    if state.get("active_skills"):
        system_prompt += f"\n\nRules & Status:\n" + "\n".join(state['active_skills'])

    # In a dynamic implementation, we convert MCP tool schemas to LangChain tool format
    # For now, we manually bind the tool names the LLM should use
    llm_with_tools = llm.bind_tools(REDMINE_MCP_TOOLS)
    
    messages = [{"role": "system", "content": system_prompt}] + state["messages"]
    response = llm_with_tools.invoke(messages)
    
    if hasattr(response, "tool_calls") and response.tool_calls:
        return {"tool_calls": response.tool_calls, "messages": [response]}
    
    # Convert response.content to string if it's a list (MessageContent format)
    content = response.content
    if isinstance(content, list):
        content = ''.join(
            item.get('text', '') if isinstance(item, dict) else str(item)
            for item in content
        )
    else:
        content = str(content) if content else ''
    
    return {"final_answer": content, "messages": [response]}
