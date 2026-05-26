from src.logger import get_logger
from src.state import AgentState

logger = get_logger("approval_gate")

_DESTRUCTIVE_SUFFIX = "_delete"

_EXPLICIT_DESTRUCTIVE = frozenset({
    "issues_delete",
    "users_delete",
    "projects_delete",
    "time_entries_delete",
    "attachments_delete",
    "versions_delete",
    "wiki_pages_delete",
    "memberships_delete",
    "groups_delete",
    "issue_categories_delete",
    "issue_relations_delete",
})

_CONFIRM_KEYWORDS = ("confirm", "확인", "승인", "강제")


def _is_destructive(tool_name: str) -> bool:
    base = tool_name.split("__", 1)[-1]
    return base in _EXPLICIT_DESTRUCTIVE or base.endswith(_DESTRUCTIVE_SUFFIX)


def _is_confirmed(messages: list) -> bool:
    """마지막 사용자 메시지에 확인 키워드가 포함되면 True."""
    if not messages:
        return False
    last = messages[-1].content.lower()
    return any(kw in last for kw in _CONFIRM_KEYWORDS)


async def approval_gate_node(state: AgentState) -> dict:
    """파괴적 도구 호출을 실행 전에 검사하여 명시적 확인 없이는 차단한다."""
    tool_calls = state.get("tool_calls") or []
    destructive = [c for c in tool_calls if _is_destructive(c["name"])]

    if not destructive:
        return {}

    messages = state.get("messages") or []
    if _is_confirmed(messages):
        logger.info("[approval_gate] destructive tools confirmed by user: %s",
                    [c["name"] for c in destructive])
        return {}

    names = [c["name"] for c in destructive]
    logger.warning("[approval_gate] blocking destructive tools: %s", names)

    warning = (
        "파괴적 작업 차단: 다음 도구는 취소 불가능합니다 — "
        f"{', '.join(names)}\n"
        "실행을 원하면 메시지에 'confirm' 또는 '확인'을 포함하여 재요청하세요."
    )
    return {"tool_calls": [], "final_answer": warning}
