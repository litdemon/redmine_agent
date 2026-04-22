import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks
from pydantic import BaseModel
import uvicorn
from dotenv import load_dotenv
from src.scheduler import scheduler_manager
from src.agent import agent
from langchain_core.messages import HumanMessage

load_dotenv()

# Helper to run agent
def run_agent_task(user_input: str, user_id: str = "1"):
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

# 09:00 Fixed Report Job
def daily_report_job():
    project_ids = os.getenv("REPORT_PROJECT_IDS", "2").split(",")
    for pid in project_ids:
        print(f"[Scheduler] Running daily report for Project ID: {pid}")
        run_agent_task(f"Project ID {pid}의 현재 진행 상황을 요약해서 보고해줘.")

# Lifespan context manager for startup and shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup logic
    scheduler_manager.add_job(
        daily_report_job, 
        'cron', 
        'daily_9am_report', 
        hour=9, 
        minute=0
    )
    print("Scheduler started and fixed 9am job registered.")
    yield
    # Shutdown logic (optional)
    print("Scheduler shutdown.")

app = FastAPI(title="Redmine Task Management Agent API", lifespan=lifespan)

@app.post("/webhook/redmine")
async def redmine_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.json()
    print(f"Received webhook: {payload.get('payload', {}).get('action')}")
    
    # Check for issue opened action
    inner_payload = payload.get("payload", {})
    if inner_payload.get("action") == "opened":
        issue = inner_payload.get("issue", {})
        issue_id = issue.get("id")
        subject = issue.get("subject")
        
        # Run agent in background to process the new issue
        prompt = f"새로운 이슈가 생성되었습니다: #{issue_id} {subject}. 내용을 분석하고 필요한 조치를 취해줘."
        background_tasks.add_task(run_agent_task, prompt)
        
    return {"status": "accepted"}

@app.get("/health")
def health_check():
    return {"status": "ok", "jobs": scheduler_manager.list_jobs()}

def start_server():
    port = int(os.getenv("SERVER_PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
