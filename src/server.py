import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from pydantic import BaseModel
import uvicorn
from dotenv import load_dotenv
from src.scheduler import scheduler_manager
from src.jobs import daily_report_job, on_webhook_issue_created, on_webhook_issue_updated, on_webhook_issue_closed

load_dotenv()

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
    # Startup logic
    try:
        scheduler_manager.add_job(
            daily_report_job, 
            'cron', 
            'daily_9am_report', 
            hour=9, 
            minute=0
        )
        print("✅ Scheduler started and fixed 9am job registered.")
    except Exception as e:
        print(f"⚠️ Scheduler job registration failed: {e}")
    
    yield
    
    # Shutdown logic
    try:
        scheduler_manager.scheduler.shutdown()
        print("✅ Scheduler shutdown completed.")
    except Exception as e:
        print(f"⚠️ Scheduler shutdown error: {e}")

app = FastAPI(title="Redmine Task Management Agent API", lifespan=lifespan)

@app.post("/webhook/redmine")
async def redmine_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.json()
    inner_payload = payload.get("payload", {})
    action = inner_payload.get("action")
    issue = inner_payload.get("issue", {})
    issue_id = issue.get("id")
    subject = issue.get("subject", "")

    print(f"Received webhook: action={action} issue=#{issue_id}")

    if action == "opened":
        background_tasks.add_task(on_webhook_issue_created, issue_id, subject)
    elif action == "updated":
        journal = inner_payload.get("journal", {})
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
        print(f"📝 Received prompt from user {request.user_id}: {request.prompt[:100]}...")
        
        # Agent 실행
        from src.agent import agent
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
            "error": None,
            "final_answer": None
        }

        result = await agent.ainvoke(state)
        response_text = result.get('final_answer', '응답을 생성할 수 없습니다.')
        
        # Convert response to string if it's a list (MessageContent format)
        if isinstance(response_text, list):
            response_text = ''.join(
                item.get('text', '') if isinstance(item, dict) else str(item)
                for item in response_text
            )
        else:
            response_text = str(response_text) if response_text else '응답을 생성할 수 없습니다.'
        
        print(f"✅ Agent response generated for user {request.user_id}")
        
        return PromptResponse(
            response=response_text,
            user_id=request.user_id,
            status="success"
        )
        
    except Exception as e:
        import traceback
        error_msg = f"Agent 실행 중 오류 발생: {str(e)}"
        print(f"❌ Error processing prompt: {error_msg}")
        print(traceback.format_exc())
        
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
