import yaml
import os
from src.state import AgentState

def skill_creator_node(state: AgentState):
    # This node is triggered when intent is 'create_skill'
    # For now, we assume the LLM has already generated the skill structure
    # and passed it in some way. In a real flow, the LLM would call a tool.
    
    # Let's define a tool for this instead, or keep it as a node that interprets state.
    # PRD 5.2 says skill_creator_node: "사용자 요청 기반으로 새 YAML Skill 파일 생성"
    
    # For MVP, we'll check if final_answer contains a skill block or use a dummy.
    # Better yet, let's create a tool for this.
    return {}

def save_skill_tool(name: str, description: str, actions: dict):
    skill_data = {
        "name": name,
        "description": description,
        "actions": actions
    }
    file_path = f"skills/{name.lower().replace(' ', '_')}.yaml"
    with open(file_path, "w") as f:
        yaml.dump(skill_data, f)
    return f"Skill '{name}' saved successfully to {file_path}."
