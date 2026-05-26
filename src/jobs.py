import asyncio
import os
import requests
from datetime import date
from langchain_core.messages import HumanMessage
from src.logger import get_logger
from src.checkpointer import get_db_path

logger = get_logger("jobs")

_QA_CATEGORY_ID = 11
_QA_ASSIGNEE_ID = 10
_QA_STATUS_ID = 4  # 검증


def auto_qa_transition(issue_id: str) -> None:
    """개발 완료(done_ratio=100) 감지 시 이슈를 QA 범주·담당자·상태로 자동 전환한다.

    에이전트를 거치지 않고 Redmine REST API를 직접 호출하므로 루프가 발생하지 않는다.
    """
    redmine_url = os.getenv("REDMINE_URL", "").rstrip("/")
    api_key = os.getenv("REDMINE_API_KEY", "")
    if not redmine_url or not api_key:
        logger.warning("[auto_qa] 환경변수 미설정, QA 전환 건너뜀: issue #%s", issue_id)
        return
    url = f"{redmine_url}/issues/{issue_id}.json"
    payload = {"issue": {
        "category_id": _QA_CATEGORY_ID,
        "assigned_to_id": _QA_ASSIGNEE_ID,
        "status_id": _QA_STATUS_ID,
        "notes": "자동 QA 전환: 개발 완료(done_ratio=100) 감지",
    }}
    headers = {"X-Redmine-API-Key": api_key, "Content-Type": "application/json"}
    try:
        resp = requests.put(url, json=payload, headers=headers, timeout=10)
        resp.raise_for_status()
        logger.info("[auto_qa] issue #%s → QA 전환 완료 (category=%d, assignee=%d)",
                    issue_id, _QA_CATEGORY_ID, _QA_ASSIGNEE_ID)
    except Exception as e:
        logger.warning("[auto_qa] issue #%s QA 전환 실패: %s", issue_id, e)


async def _run_agent_task_async(
    user_input: str,
    user_id: str = "1",
    thread_id: str = "default",
) -> dict:
    from src.agent import create_agent
    from src.domains.redmine import RedmineDomainAdapter
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    from langgraph.errors import GraphRecursionError

    state = {
        "messages": [HumanMessage(content=user_input)],
        "user_id": user_id,
        "intent": "",
        "tool_calls": [],
        "tool_results": [],
        "rag_context": "",
        "active_skills": [],
        "mcp_tools": [],
        "tool_registry": {},
        "tool_definitions": {},
        "tool_mapping": {},
        "selected_tool_names": [],
        "forbidden_tools": [],
        "error": None,
        "final_answer": None,
    }
    try:
        async with AsyncSqliteSaver.from_conn_string(get_db_path()) as checkpointer:
            job_agent = create_agent(checkpointer, domain=RedmineDomainAdapter())
            result = await job_agent.ainvoke(
                state,
                config={
                    "recursion_limit": 20,
                    "configurable": {"thread_id": thread_id},
                },
            )
        logger.info("[Agent Response] thread=%s %s", thread_id, result.get('final_answer'))
        return result
    except GraphRecursionError:
        logger.warning("[Agent] recursion limit reached: %.80s", user_input)
        return {"final_answer": "처리 중 반복 한도 초과. 이슈를 직접 확인해 주세요."}


def run_agent_task(user_input: str, user_id: str = "1", thread_id: str = "default") -> dict:
    """Agent를 실행하는 헬퍼 함수 (sync 컨텍스트용)"""
    return asyncio.run(_run_agent_task_async(user_input, user_id, thread_id))


def daily_report_job():
    """09:00 시간에 실행되는 일일 보고 작업"""
    project_ids = os.getenv("REPORT_PROJECT_IDS", "2").split(",")
    today = date.today().isoformat()
    for pid in project_ids:
        logger.info("Running daily report for Project ID: %s", pid)
        run_agent_task(
            f"Project ID {pid}의 지난 7일간의 일감 진행 상황을 요약해서 보고해줘.",
            thread_id=f"report-{today}-{pid}",
        )


def on_webhook_issue_created(issue_id: str, subject: str, issue_data: dict | None = None):
    """새로운 이슈 생성 시 실행되는 작업"""
    issue_data = issue_data or {}
    description = issue_data.get("description") or "(설명 없음)"
    tracker = (issue_data.get("tracker") or {}).get("name", "미설정")
    priority = (issue_data.get("priority") or {}).get("name", "미설정")
    status = (issue_data.get("status") or {}).get("name", "미설정")
    author = (issue_data.get("author") or {}).get("name", "미상")

    prompt = (
        f"이슈 #{issue_id} '{subject}'에 PM Agent 분석을 추가해줘.\n\n"
        "[현재 이슈 데이터]\n"
        f"작성자: {author} / 트래커: {tracker} / 우선순위: {priority} / 상태: {status}\n"
        f"설명:\n{description}\n\n"
        "처리 (issues_update 1회로 아래를 한번에 처리):\n"
        f"- description: 기존 내용 끝에 '---' 구분선 후 [PM Agent 분석] 블록 추가 (기존 내용 수정 금지)\n"
        "- tracker_id·priority_id·due_date: 설명 분석 후 적절한 값 설정\n\n"
        "금지 사항:\n"
        "- issues_get 호출 (데이터 이미 제공됨)\n"
        "- 새 이슈 생성\n"
        "- 코멘트 추가\n"
        "- issues_update 2회 이상 호출"
    )
    run_agent_task(prompt, thread_id=f"issue-{issue_id}")


def _is_done_ratio_completed(details: list) -> bool:
    """journal.details에 done_ratio → 100 변경이 포함되어 있으면 True."""
    return any(
        d.get("property") == "attr" and d.get("name") == "done_ratio" and d.get("new_value") == "100"
        for d in details
    )


def on_webhook_issue_updated(issue_id: str, subject: str, journal: dict):
    """이슈 업데이트 시 실행되는 작업"""
    changes = journal.get("details", [])

    # 외부(타 사용자)가 done_ratio=100으로 변경 → QA 자동 전환
    if _is_done_ratio_completed(changes):
        logger.info("[jobs] issue #%s done_ratio=100 감지 → QA 자동 전환", issue_id)
        auto_qa_transition(issue_id)
        return

    change_summary = ", ".join(
        f"{c.get('name')}: {c.get('old_value')} → {c.get('new_value')}"
        for c in changes if c.get("property") == "attr"
    ) or "내용 변경"
    prompt = f"이슈 #{issue_id} '{subject}'가 업데이트되었습니다. 변경사항: {change_summary}. 추가 조치가 필요한지 확인해줘."
    run_agent_task(prompt, thread_id=f"issue-{issue_id}")


def on_webhook_issue_closed(issue_id: str, subject: str):
    """이슈 완료 시 실행되는 작업"""
    prompt = f"이슈 #{issue_id} '{subject}'가 완료 처리되었습니다. 관련된 후속 작업이나 문서화가 필요한지 확인해줘."
    run_agent_task(prompt, thread_id=f"issue-{issue_id}")
