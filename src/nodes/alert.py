import os
from redminelib import Redmine
from redminelib.exceptions import BaseRedmineError
from src.logger import get_logger
from src.state import AgentState
from dotenv import load_dotenv

logger = get_logger("alert")

load_dotenv()

class RedmineAlertManager:
    """Redmine API를 통해 unassigned issues를 관리하는 클래스"""
    
    def __init__(self):
        self.redmine_url = os.getenv("REDMINE_URL", "http://localhost:3000")
        self.api_key = os.getenv("REDMINE_API_KEY")
        
        if not self.api_key:
            raise ValueError("REDMINE_API_KEY is not set in environment variables")
        
        try:
            self.redmine = Redmine(self.redmine_url, key=self.api_key)
            # Connection test
            self.redmine.auth()
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Redmine at {self.redmine_url}: {str(e)}")
    
    def get_unassigned_issues(self, project_id=None, status_id=None):
        """
        Unassigned issues를 조회합니다.
        
        Args:
            project_id: 특정 프로젝트 ID (None이면 모든 프로젝트)
            status_id: 특정 상태 ID (기본값: 1=New, 2=In Progress 등)
        
        Returns:
            unassigned issues list
        """
        try:
            filters = {
                'assigned_to_id': '!*'  # Unassigned (not assigned to anyone)
            }
            
            # Optional: 특정 프로젝트로 필터링
            if project_id:
                filters['project_id'] = project_id
            
            # Optional: 특정 상태만 포함 (New, In Progress 등)
            if status_id:
                filters['status_id'] = status_id
            else:
                # 기본값: Open status (1, 2) - 종료되지 않은 이슈만
                filters['status_id'] = 'open'
            
            issues = self.redmine.issue.filter(**filters)
            return list(issues)
        
        except BaseRedmineError as e:
            logger.error("Redmine API error: %s", e)
            return []
        except Exception as e:
            logger.error("Error fetching unassigned issues: %s", e)
            return []
    
    def format_issues_alert(self, issues):
        """Issues를 사람이 읽을 수 있는 형식으로 변환합니다."""
        if not issues:
            return None
        
        alert_details = []
        for issue in issues:
            try:
                detail = f"#{issue.id}: {issue.subject} [Priority: {issue.priority.name}]"
                alert_details.append(detail)
            except Exception as e:
                logger.warning("Error formatting issue #%s: %s", issue.id, e)
                detail = f"#{issue.id}: {getattr(issue, 'subject', 'Unknown')}"
                alert_details.append(detail)
        
        return "\n".join(alert_details)

# Global instance
try:
    alert_manager = RedmineAlertManager()
except Exception as e:
    logger.warning("RedmineAlertManager initialization failed: %s", e)
    alert_manager = None

def alert_node(state: AgentState):
    """
    Unassigned issues를 확인하고 알림을 생성하는 노드입니다.
    
    Args:
        state: AgentState
    
    Returns:
        state에 추가될 dictionary
    """
    if not alert_manager:
        return {"error": "Redmine connection not initialized"}
    
    try:
        # Unassigned issues 조회
        unassigned_issues = alert_manager.get_unassigned_issues()
        
        if unassigned_issues:
            count = len(unassigned_issues)
            logger.debug(
                "Found %d unassigned issues: %s",
                count, [i.id for i in unassigned_issues],
            )
            formatted_issues = alert_manager.format_issues_alert(unassigned_issues)
            
            alert_message = (
                f"🚨 Alert: Found {count} unassigned issue(s) that need attention.\n\n"
                f"Details:\n{formatted_issues}"
            )
            
            return {
                "final_answer": alert_message,
                "unassigned_issues": unassigned_issues
            }
        
        return {"final_answer": "No unassigned issues found. All issues are properly assigned."}
    
    except Exception as e:
        error_msg = f"Error checking for unassigned issues: {str(e)}"
        logger.error("%s", error_msg)
        return {"error": error_msg}
