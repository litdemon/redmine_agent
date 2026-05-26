import json
from src.logger import get_logger
from src.state import AgentState
from src.factory.llm_factory import get_cheap_llm
from src.tracer import log_tool_selection

logger = get_logger("tool_selector")

_MEMORY_SERVER = "memory"

# intent 기반 폴백용 허용 도구 집합 (LLM 실패 시 사용)
_INTENT_TOOL_GROUPS: dict[str, set[str]] = {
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
        "issues_list", "projects_list", "users_list", "my_account_get",
    },
    "unknown": set(),
}

_SYSTEM = """You are a tool selector for a Redmine API agent.

Task: {message}
Active skills: {skill_names}

Available tools (name: one-line description):
{tool_list}

Select the minimum set of tools needed to complete this task.
Always include memory server tools if memory recording may be needed.
Respond with JSON only — no explanation, no markdown fences:
{{"tools": ["tool_name_1", "tool_name_2"]}}"""


async def tool_selector_node(state: AgentState) -> dict:
    mcp_tools = state.get("mcp_tools") or []
    if not mcp_tools:
        return {"selected_tool_names": []}

    messages = state.get("messages") or []
    message_text = messages[-1].content if messages else ""
    intent = state.get("intent", "unknown")

    # "Skill: {name}" 첫 줄에서 이름만 추출
    skill_names: list[str] = []
    for block in state.get("active_skills") or []:
        for line in block.splitlines():
            if line.startswith("Skill:"):
                skill_names.append(line[6:].strip())
                break

    selectable = [t for t in mcp_tools if t.get("server") != _MEMORY_SERVER]
    memory_names = [t["name"] for t in mcp_tools if t.get("server") == _MEMORY_SERVER]

    tool_list = "\n".join(
        f"{t['name']}: {t['description'].splitlines()[0] if t['description'] else ''}"
        for t in selectable
    )

    selected_names: list[str] = []

    try:
        llm = get_cheap_llm()
        prompt = _SYSTEM.format(
            message=message_text,
            skill_names=", ".join(skill_names) or "none",
            tool_list=tool_list,
        )
        response = await llm.ainvoke([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "Select tools now."},
        ])
        raw = response.content.strip()
        if "```" in raw:
            raw = raw.split("```")[1].lstrip("json").strip()
        data = json.loads(raw)
        selected_names = [n for n in (data.get("tools") or []) if isinstance(n, str)]
        logger.info("[tool_selector] %d → %d tools selected (llm)",
                    len(selectable), len(selected_names))
        log_tool_selection(intent, selected_names, "llm")
    except Exception as e:
        logger.warning("[tool_selector] LLM failed (%s), using intent fallback", e)
        fallback = _INTENT_TOOL_GROUPS.get(intent, set())
        # 네임스페이스 접두어를 제거한 base name으로 fallback 그룹과 매칭
        selected_names = [
            t["name"] for t in selectable
            if t["name"].split("__", 1)[-1] in fallback
        ]
        logger.info("[tool_selector] %d → %d tools selected (fallback)",
                    len(selectable), len(selected_names))
        log_tool_selection(intent, selected_names, "fallback")

    # memory 도구는 항상 포함 (순서 보존, 중복 제거)
    all_selected = list(dict.fromkeys(selected_names + memory_names))

    return {"selected_tool_names": all_selected}
