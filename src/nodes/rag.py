import os
import urllib3
import requests
from src.logger import get_logger
from src.state import AgentState
from dotenv import load_dotenv

load_dotenv()

logger = get_logger("rag")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# domain 키워드 → Qdrant 컬렉션명 매핑
_DOMAIN_COLLECTIONS: dict[str, str] = {
    "redmine": "redmine_docs",
    "jira": "jira_docs",
    "github": "github_docs",
}

_EMBED_MODEL = None
_EMBED_DIM = 384  # BAAI/bge-small-en-v1.5


def _get_embed_model():
    global _EMBED_MODEL
    if _EMBED_MODEL is None:
        from fastembed import TextEmbedding
        _EMBED_MODEL = TextEmbedding("BAAI/bge-small-en-v1.5")
    return _EMBED_MODEL


def _qdrant_session(api_key: str | None) -> requests.Session:
    session = requests.Session()
    session.verify = False
    if api_key:
        session.headers["api-key"] = api_key
    return session


def _get_collection_info(session: requests.Session, qdrant_url: str, name: str) -> dict | None:
    try:
        r = session.get(f"{qdrant_url}/collections/{name}", timeout=5)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json().get("result", {})
    except Exception:
        return None


def _get_available_collections(session: requests.Session, qdrant_url: str) -> set[str]:
    try:
        r = session.get(f"{qdrant_url}/collections", timeout=5)
        r.raise_for_status()
        return {c["name"] for c in r.json().get("result", {}).get("collections", [])}
    except Exception:
        return set()


def _resolve_collection(intent: str, available: set[str]) -> str | None:
    """intent에서 domain을 추론해 컬렉션명을 반환한다. 없으면 첫 번째 사용 가능한 컬렉션."""
    for domain, coll in _DOMAIN_COLLECTIONS.items():
        if domain in intent.lower() and coll in available:
            return coll
    return next(iter(available), None)


def _search(
    session: requests.Session, qdrant_url: str,
    collection: str, vector: list[float], limit: int = 3,
) -> list[dict]:
    try:
        r = session.post(
            f"{qdrant_url}/collections/{collection}/points/search",
            json={"vector": vector, "limit": limit, "with_payload": True},
            timeout=10,
        )
        r.raise_for_status()
        return r.json().get("result", [])
    except Exception as e:
        logger.debug("[rag] search failed '%s': %s", collection, e)
        return []


def rag_node(state: AgentState):
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
    qdrant_api_key = (
        os.getenv("QDRANT_API_KEY") or os.getenv("QDRANT_SERVICE_API_KEY") or None
    )

    messages = state.get("messages") or []
    query = messages[-1].content if messages else ""
    intent = state.get("intent", "default")

    if not query:
        return {"rag_context": ""}

    try:
        session = _qdrant_session(qdrant_api_key)
        available = _get_available_collections(session, qdrant_url)
        if not available:
            logger.info("[rag] no collections available")
            return {"rag_context": ""}

        collection = _resolve_collection(intent, available)
        if not collection:
            return {"rag_context": ""}

        # 컬렉션 벡터 차원이 모델 차원과 일치하는지 확인
        info = _get_collection_info(session, qdrant_url, collection)
        if info:
            vectors_config = info.get("config", {}).get("params", {}).get("vectors", {})
            dim = vectors_config.get("size") if isinstance(vectors_config, dict) else None
            if dim and dim != _EMBED_DIM:
                logger.info("[rag] dimension mismatch: collection=%d model=%d, skip", dim, _EMBED_DIM)
                return {"rag_context": ""}

        model = _get_embed_model()
        vector = list(model.embed([query]))[0].tolist()

        results = _search(session, qdrant_url, collection, vector)
        if not results:
            logger.info("[rag] no results from '%s'", collection)
            return {"rag_context": ""}

        parts = []
        for r in results:
            score = r.get("score", 0)
            payload = r.get("payload") or {}
            source = payload.get("source") or payload.get("url") or "unknown"
            text = payload.get("text") or payload.get("content") or ""
            metadata = payload.get("metadata") or {
                k: v for k, v in payload.items()
                if k not in {"source", "url", "text", "content"}
            }
            metadata_text = f" metadata={metadata}" if metadata else ""
            parts.append(f"[source={source} score={score:.3f}{metadata_text}] {text[:500]}")

        rag_context = "\n".join(parts)
        logger.info("[rag] %d results from '%s'", len(results), collection)
        return {"rag_context": rag_context}

    except Exception as e:
        logger.info("[rag] skip (%s)", type(e).__name__)
        logger.debug("[rag] unavailable (%s): %s", qdrant_url, e)
        return {"rag_context": ""}
