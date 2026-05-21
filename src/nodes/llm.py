import os
from datetime import date
from dotenv import load_dotenv
from src.logger import get_logger
from src.state import AgentState
from src.factory.llm_factory import get_llm
from src.nodes.tool_selector import _MEMORY_SERVER

logger = get_logger("llm")

load_dotenv()


def _load_kernel_prompt() -> str:
    if os.path.exists("config/kernel_prompt.md"):
        with open("config/kernel_prompt.md", encoding="utf-8") as f:
            return f.read()
    return "You are a task management agent. Use the provided tools to help the user."


def _load_domain_prompt() -> str:
    if os.path.exists("config/domain_prompt.md"):
        with open("config/domain_prompt.md", encoding="utf-8") as f:
            return f.read()
    return ""


def _build_system_prompt() -> str:
    kernel = _load_kernel_prompt().replace("{today}", date.today().isoformat())
    domain = _load_domain_prompt()
    if domain and ("{agent_id}" in domain or "{agent_name}" in domain):
        try:
            from src.redmine_context import get_agent_info  # lazy: Redmine dependency isolated
            info = get_agent_info()
            domain = domain.replace("{agent_id}", str(info["id"] or "unknown"))
            domain = domain.replace("{agent_name}", info["name"])
        except Exception:
            domain = domain.replace("{agent_id}", "unknown").replace("{agent_name}", "unknown")
    return (kernel + "\n\n" + domain).strip() if domain else kernel


async def llm_node(state: AgentState) -> dict:
    llm = get_llm()
    system_prompt = _build_system_prompt()

    if state.get("rag_context"):
        system_prompt += f"\n\nContext:\n{state['rag_context']}"
    if state.get("active_skills"):
        system_prompt += "\n\nRules & Status:\n" + "\n".join(state["active_skills"])

    mcp_tools = state.get("mcp_tools") or []
    intent = state.get("intent", "unknown")
    selected = set(state.get("selected_tool_names") or [])

    filtered_tools = [
        t for t in mcp_tools
        if t.get("server") == _MEMORY_SERVER or t["name"] in selected
    ]

    tool_schemas = [
        {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
        for t in filtered_tools
    ]

    llm_with_tools = llm.bind_tools(tool_schemas) if tool_schemas else llm
    logger.info("[llm] intent=%s, tools=%d/%d", intent, len(filtered_tools), len(mcp_tools))

    messages = [{"role": "system", "content": system_prompt}] + state["messages"]
    response = await llm_with_tools.ainvoke(messages)

    if hasattr(response, "tool_calls") and response.tool_calls:
        call_names = [c["name"] for c in response.tool_calls]
        logger.info("[llm] → tool_calls: %s", call_names)
        return {"tool_calls": response.tool_calls, "messages": [response]}

    content = response.content
    if isinstance(content, list):
        content = "".join(
            item.get("text", "") if isinstance(item, dict) else str(item)
            for item in content
        )
    else:
        content = str(content) if content else ""

    logger.info("[llm] → answer (%d chars)", len(content))
    return {"final_answer": content, "messages": [response]}
