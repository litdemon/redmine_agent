import os
import logging
from qdrant_client import QdrantClient
from src.state import AgentState
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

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

        return {"rag_context": rag_context}
    except Exception as e:
        logger.debug("RAG unavailable (%s): %s", qdrant_url, e)
        return {"rag_context": ""}
