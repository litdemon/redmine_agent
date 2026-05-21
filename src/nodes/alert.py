import os
from redminelib import Redmine
from redminelib.exceptions import BaseRedmineError
from src.logger import get_logger
from src.state import AgentState
from dotenv import load_dotenv

logger = get_logger("alert")

load_dotenv()


class RedmineAlertManager:
    def __init__(self):
        self.redmine_url = os.getenv("REDMINE_URL", "http://localhost:3000")
        self.api_key = os.getenv("REDMINE_API_KEY")

        if not self.api_key:
            raise ValueError("REDMINE_API_KEY is not set in environment variables")

        self.redmine = Redmine(self.redmine_url, key=self.api_key)
        self.redmine.auth()

    def get_unassigned_issues(self, project_id=None, status_id=None):
        try:
            filters = {"assigned_to_id": "!*"}
            if project_id:
                filters["project_id"] = project_id
            filters["status_id"] = status_id if status_id else "open"
            return list(self.redmine.issue.filter(**filters))
        except BaseRedmineError as e:
            logger.error("Redmine API error: %s", e)
            return []
        except Exception as e:
            logger.error("Error fetching unassigned issues: %s", e)
            return []

    def format_issues_alert(self, issues):
        if not issues:
            return None
        lines = []
        for issue in issues:
            try:
                lines.append(f"#{issue.id}: {issue.subject} [Priority: {issue.priority.name}]")
            except Exception as e:
                logger.warning("Error formatting issue #%s: %s", issue.id, e)
                lines.append(f"#{issue.id}: {getattr(issue, 'subject', 'Unknown')}")
        return "\n".join(lines)


_alert_manager: RedmineAlertManager | None = None


def get_alert_manager() -> RedmineAlertManager | None:
    global _alert_manager
    if _alert_manager is None:
        try:
            _alert_manager = RedmineAlertManager()
        except Exception as e:
            logger.warning("RedmineAlertManager initialization failed: %s", e)
    return _alert_manager


def alert_node(state: AgentState) -> dict:
    manager = get_alert_manager()
    if not manager:
        return {"error": "Redmine connection not initialized"}

    try:
        unassigned_issues = manager.get_unassigned_issues()
        if unassigned_issues:
            count = len(unassigned_issues)
            logger.debug("Found %d unassigned issues: %s", count, [i.id for i in unassigned_issues])
            formatted = manager.format_issues_alert(unassigned_issues)
            return {
                "final_answer": f"Alert: Found {count} unassigned issue(s).\n\nDetails:\n{formatted}",
            }
        return {"final_answer": "No unassigned issues found. All issues are properly assigned."}
    except Exception as e:
        error_msg = f"Error checking for unassigned issues: {str(e)}"
        logger.error("%s", error_msg)
        return {"error": error_msg}
