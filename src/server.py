import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from pydantic import BaseModel
import uvicorn
from dotenv import load_dotenv
from src.logger import get_logger
from src.redmine_context import get_agent_info
from src.scheduler import scheduler_manager
from src.checkpointer import get_db_path
from src.jobs import daily_report_job, on_webhook_issue_created, on_webhook_issue_updated, on_webhook_issue_closed

load_dotenv()

logger = get_logger("server")

# Pydantic models for API
class PromptRequest(BaseModel):
    prompt: str
    user_id: str = "web_user"

class PromptResponse(BaseModel):
    response: str
    user_id: str
    status: str = "success"

# Lifespan context manager for startup and shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    from src.agent import create_agent
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    async with AsyncSqliteSaver.from_conn_string(get_db_path()) as checkpointer:
        app.state.agent = create_agent(checkpointer)
        logger.info("Agent initialized with AsyncSqliteSaver: %s", get_db_path())

        try:
            scheduler_manager.add_job(
                daily_report_job,
                'cron',
                'daily_9am_report',
                hour=9,
                minute=0
            )
            logger.info("Scheduler started and fixed 9am job registered.")
        except Exception as e:
            logger.warning("Scheduler job registration failed: %s", e)

        yield

        try:
            scheduler_manager.scheduler.shutdown()
            logger.info("Scheduler shutdown completed.")
        except Exception as e:
            logger.warning("Scheduler shutdown error: %s", e)

app = FastAPI(title="Redmine Task Management Agent API", lifespan=lifespan)

@app.post("/webhook/redmine")
async def redmine_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.json()
    inner_payload = payload.get("payload", {})
    action = inner_payload.get("action")
    issue = inner_payload.get("issue", {})
    issue_id = issue.get("id")
    subject = issue.get("subject", "")

    logger.debug("Received webhook: action=%s issue=#%s subject=%s", action, issue_id, subject)

    if action == "opened":
        author_id = issue.get("author", {}).get("id")
        agent_id = get_agent_info()["id"]
        if agent_id and author_id == agent_id:
            logger.debug("Skipping webhook: issue #%s created by agent", issue_id)
            return {"status": "skipped", "reason": "agent_created"}
        background_tasks.add_task(on_webhook_issue_created, issue_id, subject, issue)
    elif action == "updated":
        journal = inner_payload.get("journal", {})
        journal_user_id = journal.get("user", {}).get("id")
        agent_id = get_agent_info()["id"]
        if agent_id and journal_user_id == agent_id:
            logger.debug("Skipping webhook: issue #%s updated by agent", issue_id)
            return {"status": "skipped", "reason": "agent_updated"}
        background_tasks.add_task(on_webhook_issue_updated, issue_id, subject, journal)
    elif action == "closed":
        background_tasks.add_task(on_webhook_issue_closed, issue_id, subject)

    return {"status": "accepted", "action": action, "issue_id": issue_id}

@app.post("/prompt", response_model=PromptResponse)
async def handle_user_prompt(request: PromptRequest):
    """
    사용자로부터 평문 prompt를 받아서 Agent를 실행하고 결과를 반환합니다.

    사용 예시:
    curl -X POST "http://localhost:5000/prompt" \
         -H "Content-Type: application/json" \
         -d '{"prompt": "Redmine 프로젝트 현황을 보고해줘", "user_id": "user123"}'
    """
    try:
        logger.info("Received prompt from user %s: %.100s...", request.user_id, request.prompt)

        from langchain_core.messages import HumanMessage

        state = {
            "messages": [HumanMessage(content=request.prompt)],
            "user_id": request.user_id,
            "intent": "",
            "tool_calls": [],
            "tool_results": [],
            "rag_context": "",
            "active_skills": [],
            "mcp_tools": [],
            "selected_tool_names": [],
            "error": None,
            "final_answer": None
        }

        start_time = time.monotonic()
        result = await request.app.state.agent.ainvoke(
            state,
            config={
                "recursion_limit": 15,
                "configurable": {"thread_id": f"user-{request.user_id}"},
            },
        )
        elapsed_ms = (time.monotonic() - start_time) * 1000

        response_text = result.get('final_answer', '응답을 생성할 수 없습니다.')

        # Convert response to string if it's a list (MessageContent format)
        if isinstance(response_text, list):
            response_text = ''.join(
                item.get('text', '') if isinstance(item, dict) else str(item)
                for item in response_text
            )
        else:
            response_text = str(response_text) if response_text else '응답을 생성할 수 없습니다.'

        logger.info("Agent response generated for user %s (%.0fms)", request.user_id, elapsed_ms)

        return PromptResponse(
            response=response_text,
            user_id=request.user_id,
            status="success"
        )

    except Exception as e:
        error_msg = f"Agent 실행 중 오류 발생: {str(e)}"
        logger.exception("Error processing prompt: %s", error_msg)

        raise HTTPException(
            status_code=500,
            detail=error_msg
        )

@app.get("/health")
def health_check():
    return {"status": "ok", "jobs": scheduler_manager.list_jobs()}

def start_server():
    port = int(os.getenv("SERVER_PORT", 5000))
    uvicorn.run(app, host="0.0.0.0", port=port)
