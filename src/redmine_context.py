import os
from redminelib import Redmine
from dotenv import load_dotenv
from src.logger import get_logger

load_dotenv()

logger = get_logger("redmine_context")

_agent_info: dict | None = None


def get_agent_info() -> dict:
    """Agent 자신의 Redmine 계정 정보를 조회한다 (프로세스당 1회 캐시)."""
    global _agent_info
    if _agent_info is not None:
        return _agent_info
    try:
        redmine = Redmine(
            os.getenv("REDMINE_URL", "http://localhost:3000"),
            key=os.getenv("REDMINE_API_KEY"),
        )
        user = redmine.user.get("current")
        try:
            name = f"{user.firstname} {user.lastname}".strip() or user.login
        except Exception:
            name = "Unknown"
        _agent_info = {"id": user.id, "name": name}
        logger.info("Agent Redmine account: id=%d name=%s", user.id, name)
    except Exception as e:
        logger.warning("Failed to resolve agent account info: %s", e)
        _agent_info = {"id": None, "name": "Unknown"}
    return _agent_info
