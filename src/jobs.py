import os
from langchain_core.messages import HumanMessage

def run_agent_task(user_input: str, user_id: str = "1"):
    """Agent를 실행하는 헬퍼 함수"""
    from src.agent import agent
    
    state = {
        "messages": [HumanMessage(content=user_input)],
        "user_id": user_id,
        "intent": "",
        "tool_calls": [],
        "tool_results": [],
        "rag_context": "",
        "active_skills": [],
        "error": None,
        "final_answer": None
    }
    result = agent.invoke(state)
    print(f"[Agent Response] {result.get('final_answer')}")
    return result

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
