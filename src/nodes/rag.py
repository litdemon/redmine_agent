# STATUS: MVP — 실제 임베딩 검색을 수행하지 않습니다.
# 현재 동작: Qdrant 연결 확인 후 컬렉션 존재 시 고정 문자열 반환
# TODO: langchain-qdrant 또는 직접 임베딩(sentence-transformers)으로 유사도 검색 구현

import os
from qdrant_client import QdrantClient
from src.logger import get_logger
from src.state import AgentState
from dotenv import load_dotenv

load_dotenv()

logger = get_logger("rag")

def rag_node(state: AgentState):
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_api_key = os.getenv("QDRANT_API_KEY")

    try:
        client = QdrantClient(
            url=qdrant_url,
            api_key=qdrant_api_key if qdrant_api_key else None,
            prefer_grpc=False,
            verify=False,
            timeout=5,
        )

        last_message = state['messages'][-1].content

        collections = client.get_collections().collections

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
