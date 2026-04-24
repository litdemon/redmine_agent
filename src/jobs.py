import asyncio
import os
from langchain_core.messages import HumanMessage


async def _run_agent_task_async(user_input: str, user_id: str = "1") -> dict:
    from src.agent import agent

    state = {
        "messages": [HumanMessage(content=user_input)],
        "user_id": user_id,
        "intent": "",
        "tool_calls": [],
        "tool_results": [],
        "rag_context": "",
        "active_skills": [],
        "mcp_tools": [],
        "error": None,
        "final_answer": None,
    }
    result = await agent.ainvoke(state)
    print(f"[Agent Response] {result.get('final_answer')}")
    return result


def run_agent_task(user_input: str, user_id: str = "1") -> dict:
    """Agent를 실행하는 헬퍼 함수 (sync 컨텍스트용)"""
    return asyncio.run(_run_agent_task_async(user_input, user_id))


def daily_report_job():
    """09:00 시간에 실행되는 일일 보고 작업"""
    project_ids = os.getenv("REPORT_PROJECT_IDS", "2").split(",")
    for pid in project_ids:
        print(f"[Scheduler] Running daily report for Project ID: {pid}")
        run_agent_task(f"Project ID {pid}의 현재 진행 상황을 요약해서 보고해줘.")


def on_webhook_issue_created(issue_id: str, subject: str):
    """새로운 이슈 생성 시 실행되는 작업"""
    prompt = f"새로운 이슈가 생성되었습니다: #{issue_id} {subject}. 내용을 분석하고 필요한 조치를 취해줘."
    run_agent_task(prompt)


def on_webhook_issue_updated(issue_id: str, subject: str, journal: dict):
    """이슈 업데이트 시 실행되는 작업"""
    changes = journal.get("details", [])
    change_summary = ", ".join(
        f"{c.get('name')}: {c.get('old_value')} → {c.get('new_value')}"
        for c in changes if c.get("property") == "attr"
    ) or "내용 변경"
    prompt = f"이슈 #{issue_id} '{subject}'가 업데이트되었습니다. 변경사항: {change_summary}. 추가 조치가 필요한지 확인해줘."
    run_agent_task(prompt)


def on_webhook_issue_closed(issue_id: str, subject: str):
    """이슈 완료 시 실행되는 작업"""
    prompt = f"이슈 #{issue_id} '{subject}'가 완료 처리되었습니다. 관련된 후속 작업이나 문서화가 필요한지 확인해줘."
    run_agent_task(prompt)
