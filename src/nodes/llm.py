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
    }
    # ... other tools can be added here
]

def load_system_prompt():
    prompt_path = "config/system_prompt.md"
    if os.path.exists(prompt_path):
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()
    return "You are a Redmine Task Management Agent. Use the provided MCP tools to interact with Redmine."

def llm_node(state: AgentState):
    llm = ChatAnthropic(model="claude-3-5-sonnet-20240620", anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"))
    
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
    
    return {"final_answer": response.content, "messages": [response]}
