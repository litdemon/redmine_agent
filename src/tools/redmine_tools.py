import os
import yaml
from langchain_core.tools import tool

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
