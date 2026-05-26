import json
import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, List
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException, Cookie
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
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

_FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")

_NODE_STATUS = {
    "skill_selector": "스킬 분석 중...",
    "mcp_loader": "도구 로드 중...",
    "tool_selector": "도구 선택 중...",
    "llm": "응답 생성 중...",
    "tool_executor": "도구 실행 중...",
    "alert": "알림 확인 중...",
}


# Pydantic models for API
class ConfigStatusResponse(BaseModel):
    ok: bool
    missing: Dict[str, str]
    provider: str
    model: str
    redmine_url: str


class PromptRequest(BaseModel):
    prompt: str
    user_id: str = "web_user"

class PromptResponse(BaseModel):
    response: str
    user_id: str
    status: str = "success"

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []
    session_id: str = ""


# Lifespan context manager for startup and shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    from src.agent import create_agent
    from src.domains.redmine import RedmineDomainAdapter
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    from src.setup_handler import check_missing_vars

    missing = check_missing_vars()
    if missing:
        for var, desc in missing.items():
            logger.warning("[startup] 필수 설정 누락: %s (%s)", var, desc)

    app.state.agent = None

    async with AsyncSqliteSaver.from_conn_string(get_db_path()) as checkpointer:
        from src.nodes.mcp_loader import preload_tools
        await preload_tools()
        try:
            app.state.agent = create_agent(checkpointer, domain=RedmineDomainAdapter())
            logger.info("Agent initialized with AsyncSqliteSaver: %s", get_db_path())
        except Exception as e:
            logger.error("[startup] 에이전트 초기화 실패: %s", e)

        try:
            scheduler_manager.start()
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
            if scheduler_manager._initialized and scheduler_manager.scheduler.running:
                scheduler_manager.scheduler.shutdown()
            logger.info("Scheduler shutdown completed.")
        except Exception as e:
            logger.warning("Scheduler shutdown error: %s", e)

app = FastAPI(title="Redmine Task Management Agent API", lifespan=lifespan)


@app.get("/api/config-status", response_model=ConfigStatusResponse)
def config_status():
    from src.setup_handler import check_missing_vars
    missing = check_missing_vars()
    return ConfigStatusResponse(
        ok=len(missing) == 0,
        missing=missing,
        provider=os.getenv("LLM_PROVIDER", ""),
        model=os.getenv("LLM_MODEL", ""),
        redmine_url=os.getenv("REDMINE_URL", ""),
    )


@app.post("/chat")
async def chat_endpoint(chat_request: ChatRequest, request: Request):
    """SSE 스트리밍 채팅 엔드포인트 (웹 UI용)"""
    if getattr(request.app.state, "agent", None) is None:
        raise HTTPException(
            status_code=503,
            detail="에이전트가 초기화되지 않았습니다. 필수 설정을 확인하세요: GET /api/config-status",
        )
    from langchain_core.messages import HumanMessage, AIMessage

    history_messages = []
    for m in chat_request.history:
        if m.role == "user":
            history_messages.append(HumanMessage(content=m.content))
        else:
            history_messages.append(AIMessage(content=m.content))
    history_messages.append(HumanMessage(content=chat_request.message))

    state = {
        "messages": history_messages,
        "user_id": "web_user",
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
    session_id = chat_request.session_id or str(uuid.uuid4())
    config = {"recursion_limit": 15, "configurable": {"thread_id": f"web-{session_id}"}}

    async def event_generator():
        try:
            async for event in request.app.state.agent.astream_events(state, config=config, version="v2"):
                kind = event["event"]
                name = event.get("name", "")

                if kind == "on_chat_model_stream":
                    chunk = event["data"].get("chunk")
                    if chunk and hasattr(chunk, "content") and chunk.content:
                        content = chunk.content
                        if isinstance(content, list):
                            content = "".join(
                                c.get("text", "") if isinstance(c, dict) else str(c)
                                for c in content
                            )
                        if content:
                            yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"

                elif kind == "on_chain_start" and name in _NODE_STATUS:
                    yield f"data: {json.dumps({'type': 'status', 'content': _NODE_STATUS[name]})}\n\n"

        except Exception as e:
            logger.exception("SSE stream error")
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/webhook/redmine")
async def redmine_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.json()
    inner_payload = payload.get("payload", {})
    action = inner_payload.get("action")
    issue = inner_payload.get("issue", {})
    issue_id = issue.get("id")
    subject = issue.get("subject", "")

    logger.info("[webhook] action=%s issue=#%s subject=%s payload=%s",
                action, issue_id, subject, payload)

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
            # 에이전트가 done_ratio=100으로 완료 처리했으면 QA 자동 전환
            from src.jobs import auto_qa_transition, _is_done_ratio_completed
            details = journal.get("details", [])
            if _is_done_ratio_completed(details):
                logger.info("[webhook] agent completed issue #%s → QA 자동 전환", issue_id)
                background_tasks.add_task(auto_qa_transition, issue_id)
            logger.debug("Skipping webhook: issue #%s updated by agent", issue_id)
            return {"status": "skipped", "reason": "agent_updated"}
        background_tasks.add_task(on_webhook_issue_updated, issue_id, subject, journal)
    elif action == "closed":
        background_tasks.add_task(on_webhook_issue_closed, issue_id, subject)

    return {"status": "accepted", "action": action, "issue_id": issue_id}


@app.post("/prompt", response_model=PromptResponse)
async def handle_user_prompt(prompt_request: PromptRequest, request: Request):
    try:
        logger.info("Received prompt from user %s: %.100s...", prompt_request.user_id, prompt_request.prompt)

        from langchain_core.messages import HumanMessage

        state = {
            "messages": [HumanMessage(content=prompt_request.prompt)],
            "user_id": prompt_request.user_id,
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

        start_time = time.monotonic()
        result = await request.app.state.agent.ainvoke(
            state,
            config={
                "recursion_limit": 15,
                "configurable": {"thread_id": f"user-{prompt_request.user_id}"},
            },
        )
        elapsed_ms = (time.monotonic() - start_time) * 1000

        response_text = result.get('final_answer', '응답을 생성할 수 없습니다.')
        if isinstance(response_text, list):
            response_text = ''.join(
                item.get('text', '') if isinstance(item, dict) else str(item)
                for item in response_text
            )
        else:
            response_text = str(response_text) if response_text else '응답을 생성할 수 없습니다.'

        logger.info("Agent response generated for user %s (%.0fms)", prompt_request.user_id, elapsed_ms)
        return PromptResponse(response=response_text, user_id=prompt_request.user_id, status="success")

    except Exception as e:
        error_msg = f"Agent 실행 중 오류 발생: {str(e)}"
        logger.exception("Error processing prompt: %s", error_msg)
        raise HTTPException(status_code=500, detail=error_msg)


@app.get("/health")
def health_check():
    return {"status": "ok", "jobs": scheduler_manager.list_jobs()}


# 정적 파일 서빙 (프론트엔드 빌드 결과물)
if os.path.isdir(_FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(_FRONTEND_DIST, "assets")), name="assets")

    @app.get("/favicon.svg")
    async def favicon():
        return FileResponse(os.path.join(_FRONTEND_DIST, "favicon.svg"))

    @app.get("/")
    async def serve_ui():
        return FileResponse(os.path.join(_FRONTEND_DIST, "index.html"))


def start_server():
    port = int(os.getenv("SERVER_PORT", 5000))
    uvicorn.run(app, host="0.0.0.0", port=port)
