import os
import re
from dotenv import load_dotenv
from src.logger import get_logger
from src.state import AgentState

load_dotenv()
logger = get_logger("router")

_FALLBACK_INTENTS: dict[str, str] = {
    "create_issue":     "새 이슈/일감/티켓 생성 요청",
    "query_issue":      "이슈 목록 조회, 검색, 전체 현황 확인 요청",
    "read_issue":       "특정 이슈 번호의 상세 내용, 댓글, 진행 상황 열람 요청",
    "update_issue":     "이슈 상태 변경, 담당자 수정, 내용 업데이트 요청",
    "unknown":          "위 카테고리에 해당하지 않는 일반 대화 또는 기타 요청",
}

_KEYWORD_RULES: dict[str, tuple[str, ...]] = {
    "create_issue": ("생성", "만들어", "create", "new issue", "추가", "등록"),
    "query_issue": ("조회", "검색", "찾아", "list", "query", "현황", "보여", "확인"),
    "update_issue": ("상태", "변경", "update", "status", "수정", "바꿔", "담당자"),
}

INTENT_DESCRIPTIONS: dict[str, str] = dict(_FALLBACK_INTENTS)

_SYSTEM_TEMPLATE = """You are an intent classifier for a task management agent.
Classify the user's message into exactly one of the following intents:
{intent_list}
Reply with ONLY the intent key. No explanation, no punctuation."""


def register_intents(intents: dict[str, str]) -> None:
    INTENT_DESCRIPTIONS.update(intents)


def register_keyword_rules(rules: dict[str, tuple[str, ...] | list[str]]) -> None:
    domain_rules = {intent: tuple(keywords) for intent, keywords in rules.items()}
    _KEYWORD_RULES.clear()
    _KEYWORD_RULES.update(domain_rules)
    _KEYWORD_RULES.update({
        "create_issue": ("생성", "만들어", "create", "new issue", "추가", "등록"),
        "query_issue": ("조회", "검색", "찾아", "list", "query", "현황", "보여", "확인"),
        "update_issue": ("상태", "변경", "update", "status", "수정", "바꿔", "담당자"),
    })


def _build_system_prompt() -> str:
    return _SYSTEM_TEMPLATE.format(
        intent_list="\n".join(f"- {k}: {v}" for k, v in INTENT_DESCRIPTIONS.items())
    )


async def _classify_with_groq(message: str) -> str:
    from langchain_groq import ChatGroq
    model = os.getenv("GROQ_ROUTER_MODEL", "llama-3.1-8b-instant")
    llm = ChatGroq(
        model=model,
        api_key=os.getenv("GROQ_API_KEY"),
        temperature=0,
        max_tokens=20,
    )
    response = await llm.ainvoke([
        {"role": "system", "content": _build_system_prompt()},
        {"role": "user", "content": message},
    ])
    intent = response.content.strip().lower().split()[0]
    return intent if intent in INTENT_DESCRIPTIONS else "unknown"


def _classify_with_keywords(message: str) -> str:
    msg = message.lower()
    # 단건 상세 조회 — 이슈 번호 패턴(#숫자)이 있거나 명시적 열람 키워드
    import re
    if re.search(r"#\d+|이슈\s*\d+|일감\s*\d+", msg) or any(
        k in msg for k in ["상세", "내용 봐", "내용 보여", "열람", "읽어", "show"]
    ):
        return "read_issue"
    for intent, keywords in _KEYWORD_RULES.items():
        if intent in INTENT_DESCRIPTIONS and any(k in msg for k in keywords):
            return intent
    return "unknown"


async def router_node(state: AgentState) -> dict:
    last_message = state["messages"][-1].content
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()

    if groq_api_key:
        try:
            intent = await _classify_with_groq(last_message)
            logger.debug("groq: '%s' → %s", last_message[:60], intent)
            method = "groq"
        except Exception as e:
            logger.warning("Groq router failed (%s), falling back to keywords", e)
            intent = _classify_with_keywords(last_message)
            method = "keyword-fallback"
    else:
        intent = _classify_with_keywords(last_message)
        logger.debug("keyword: '%s' → %s", last_message[:60], intent)
        method = "keyword"

    logger.info("[router] intent=%s (%s)", intent, method)
    return {"intent": intent}
