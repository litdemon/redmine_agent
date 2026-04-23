import os
import logging
from dotenv import load_dotenv
from src.state import AgentState

load_dotenv()
logger = logging.getLogger(__name__)

INTENT_DESCRIPTIONS = {
    "create_issue":     "새 이슈/일감/티켓 생성 요청",
    "query_issue":      "이슈 목록 조회, 검색, 현황 확인 요청",
    "update_issue":     "이슈 상태 변경, 담당자 수정, 내용 업데이트 요청",
    "check_unassigned": "미할당·미처리·누락 이슈 확인 요청",
    "unknown":          "위 카테고리에 해당하지 않는 일반 대화 또는 기타 요청",
}

_SYSTEM_PROMPT = """You are an intent classifier for a Redmine task management agent.
Classify the user's message into exactly one of the following intents:
{intent_list}
Reply with ONLY the intent key. No explanation, no punctuation.""".format(
    intent_list="\n".join(f"- {k}: {v}" for k, v in INTENT_DESCRIPTIONS.items())
)


def _classify_with_groq(message: str) -> str:
    from langchain_groq import ChatGroq
    model = os.getenv("GROQ_ROUTER_MODEL", "llama-3.1-8b-instant")
    llm = ChatGroq(
        model=model,
        api_key=os.getenv("GROQ_API_KEY"),
        temperature=0,
        max_tokens=20,
    )
    response = llm.invoke([
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": message},
    ])
    intent = response.content.strip().lower().split()[0]
    return intent if intent in INTENT_DESCRIPTIONS else "unknown"


def _classify_with_keywords(message: str) -> str:
    msg = message.lower()
    if any(k in msg for k in ["생성", "만들어", "create", "new issue", "추가", "등록"]):
        return "create_issue"
    if any(k in msg for k in ["조회", "검색", "찾아", "list", "query", "확인", "현황", "보여"]):
        return "query_issue"
    if any(k in msg for k in ["상태", "변경", "update", "status", "수정", "바꿔", "담당자"]):
        return "update_issue"
    if any(k in msg for k in ["미할당", "누락", "unassigned", "check", "미처리"]):
        return "check_unassigned"
    return "unknown"


def router_node(state: AgentState) -> dict:
    last_message = state["messages"][-1].content
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()

    if groq_api_key:
        try:
            intent = _classify_with_groq(last_message)
            logger.debug("Groq router: '%s' → %s", last_message[:60], intent)
        except Exception as e:
            logger.warning("Groq router failed (%s), falling back to keywords", e)
            intent = _classify_with_keywords(last_message)
    else:
        intent = _classify_with_keywords(last_message)
        logger.debug("Keyword router: '%s' → %s", last_message[:60], intent)

    return {"intent": intent}
