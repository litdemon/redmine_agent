from langchain_core.tools import tool
from src.db import RedmineDB

db = RedmineDB()

@tool
def create_redmine_issue(project_id: int, subject: str, description: str, assigned_to_id: int = None, status_id: int = 1, priority_id: int = 1):
    """Creates a new issue in Redmine."""
    issue_id = db.create_issue(project_id, subject, description, assigned_to_id, status_id, priority_id)
    return f"Successfully created issue #{issue_id}"

@tool
def query_redmine_issues(assigned_to_id: int = None, status_id: int = None):
    """Queries issues from Redmine based on assignee or status."""
    issues = db.get_issues(assigned_to_id, status_id)
    if not issues:
        return "No issues found."
    return str(issues)

@tool
def update_redmine_issue_status(issue_id: int, status_id: int):
    """Updates the status of an existing Redmine issue."""
    db.update_issue_status(issue_id, status_id)
    return f"Successfully updated issue #{issue_id} status to {status_id}"

@tool
def get_unassigned_redmine_issues():
    """Retrieves all unassigned or NEW issues from Redmine."""
    issues = db.get_unassigned_issues()
    if not issues:
        return "No unassigned issues found."
    return str(issues)

import yaml

@tool
def save_skill(name: str, description: str, actions: str):
    """Saves a new task handling rule as a Skill YAML file."""
    os.makedirs("skills", exist_ok=True)
    skill_data = {
        "name": name,
        "description": description,
        "actions": actions
    }
    file_path = f"skills/{name.lower().replace(' ', '_')}.yaml"
    with open(file_path, "w") as f:
        yaml.dump(skill_data, f)
    return f"Skill '{name}' saved successfully to {file_path}."
