import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks
import uvicorn
from dotenv import load_dotenv
from src.scheduler import scheduler_manager
from src.jobs import daily_report_job, on_webhook_issue_created

load_dotenv()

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
    print(f"Received webhook: {payload.get('payload', {}).get('action')}")
    
    # Check for issue opened action
    inner_payload = payload.get("payload", {})
    if inner_payload.get("action") == "opened":
        issue = inner_payload.get("issue", {})
        issue_id = issue.get("id")
        subject = issue.get("subject")
        
        # Run job in background
        background_tasks.add_task(on_webhook_issue_created, issue_id, subject)
        
    return {"status": "accepted"}

@app.get("/health")
def health_check():
    return {"status": "ok", "jobs": scheduler_manager.list_jobs()}

def start_server():
    port = int(os.getenv("SERVER_PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
