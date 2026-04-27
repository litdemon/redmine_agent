# STATUS: MVP — 실제 임베딩 검색을 수행하지 않습니다.
# 현재 동작: Qdrant REST API로 컬렉션 존재 확인 후 고정 문자열 반환
# TODO: 임베딩(sentence-transformers) 기반 유사도 검색 구현
#
# NOTE: qdrant_client(httpx 기반)는 Python 3.13 + TLS 1.3 불일치로 SSL 실패.
#       requests 라이브러리로 직접 REST 호출하여 우회.

import os
import urllib3
import requests
from src.logger import get_logger
from src.state import AgentState
from dotenv import load_dotenv

load_dotenv()

logger = get_logger("rag")

# requests의 InsecureRequestWarning 억제 (verify=False 사용)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _qdrant_session(api_key: str | None) -> requests.Session:
    session = requests.Session()
    session.verify = False
    if api_key:
        session.headers["api-key"] = api_key
    return session


def rag_node(state: AgentState):
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
    qdrant_api_key = os.getenv("QDRANT_API_KEY") or None

    try:
        session = _qdrant_session(qdrant_api_key)
        resp = session.get(f"{qdrant_url}/collections", timeout=5)
        resp.raise_for_status()

        collections = resp.json().get("result", {}).get("collections", [])

        rag_context = ""
        if collections:
            # TODO: 실제 임베딩 기반 유사도 검색으로 교체 (현재 MVP)
            rag_context = "Found relevant historical data in Qdrant (Simulated)."

        logger.info("[rag] %d collections → %s", len(collections), "context" if rag_context else "empty")
        return {"rag_context": rag_context}
    except Exception as e:
        logger.info("[rag] skip (%s)", type(e).__name__)
        logger.debug("RAG unavailable (%s): %s", qdrant_url, e)
        return {"rag_context": ""}
