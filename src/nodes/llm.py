import os
from datetime import date
from dotenv import load_dotenv
from src.logger import get_logger
from src.redmine_context import get_agent_info
from src.state import AgentState
from src.factory.llm_factory import get_llm

logger = get_logger("llm")

load_dotenv()

_MEMORY_SERVER = "memory"

# intent별 redmine-mcp 허용 툴 집합
# memory 서버 툴은 서버명(_MEMORY_SERVER)으로 판별해 모든 intent에 포함
INTENT_TOOL_GROUPS: dict[str, set[str]] = {
    "create_issue": {
        "issues_create", "issues_get", "issues_list",
        "projects_list", "projects_get",
        "trackers_list", "issue_statuses_list",
        "enumerations_issue_priorities_list",
        "users_list", "users_get", "my_account_get",
        "issue_categories_list", "versions_list", "custom_fields_list",
        "attachments_upload",
    },
    "query_issue": {
        "issues_list", "search", "queries_list",
        "projects_list", "projects_get",
        "trackers_list", "issue_statuses_list",
        "enumerations_issue_priorities_list",
        "users_list", "my_account_get",
        "issue_categories_list", "versions_list",
    },
    "read_issue": {
        "issues_get",
        "issue_relations_list", "issue_relations_get",
        "attachments_get",
        "projects_get", "users_get", "my_account_get",
    },
    "update_issue": {
        "issues_update", "issues_get", "issues_list",
        "issue_statuses_list", "trackers_list",
        "enumerations_issue_priorities_list",
        "users_list", "users_get", "my_account_get",
        "issue_categories_list", "versions_list",
        "issue_relations_create", "issue_relations_delete",
        "attachments_upload",
    },
    "check_unassigned": {
        # agent.py에서 alert_node로 먼저 분기되지만 방어적으로 유지
        "issues_list", "projects_list", "users_list", "my_account_get",
    },
    "unknown": set(),  # 일반 대화 — Redmine 툴 불필요
}


def _load_system_prompt() -> str:
    prompt_path = "config/system_prompt.md"
    if os.path.exists(prompt_path):
        with open(prompt_path, encoding="utf-8") as f:
            return f.read()
    return "You are a Redmine Task Management Agent. Use the provided MCP tools to interact with Redmine."


def llm_node(state: AgentState) -> dict:
    llm = get_llm()
    agent_info = get_agent_info()
    system_prompt = (
        _load_system_prompt()
        .replace("{today}", date.today().isoformat())
        .replace("{agent_id}", str(agent_info["id"] or "unknown"))
        .replace("{agent_name}", agent_info["name"])
    )

    if state.get("rag_context"):
        system_prompt += f"\n\nContext:\n{state['rag_context']}"
    if state.get("active_skills"):
        system_prompt += "\n\nRules & Status:\n" + "\n".join(state["active_skills"])

    mcp_tools = state.get("mcp_tools") or []
    intent = state.get("intent", "unknown")
    allowed_names = INTENT_TOOL_GROUPS.get(intent, set())

    filtered_tools = [
        t for t in mcp_tools
        if t.get("server") == _MEMORY_SERVER or t["name"] in allowed_names
    ]

    tool_schemas = [
        {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
        for t in filtered_tools
    ]

    llm_with_tools = llm.bind_tools(tool_schemas) if tool_schemas else llm
    logger.info("[llm] intent=%s, tools=%d/%d", intent, len(filtered_tools), len(mcp_tools))

    messages = [{"role": "system", "content": system_prompt}] + state["messages"]
    response = llm_with_tools.invoke(messages)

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
