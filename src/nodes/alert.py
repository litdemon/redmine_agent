from src.state import AgentState
from src.db import RedmineDB

db = RedmineDB()

def alert_node(state: AgentState):
    # This node checks for unassigned issues and adds them to the state
    # so the LLM can notify the user.
    unassigned_issues = db.get_unassigned_issues()
    
    if unassigned_issues:
        count = len(unassigned_issues)
        alert_msg = f"Alert: Found {count} unassigned or new issues."
        # Add to messages or a specific alert field
        return {"final_answer": f"I found {count} unassigned issues that need your attention. Would you like to review them?"}
    
    return {}
