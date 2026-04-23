# STATUS: MVP — skills/*.yaml의 규칙을 시스템 프롬프트 문자열로 주입합니다.
# 현재 동작: YAML의 name/description/actions 필드를 단순 텍스트로 변환
# TODO: 조건(trigger) 기반 동적 로딩, 우선순위 처리 구현 필요

import os
import yaml
from src.state import AgentState

def skill_loader_node(state: AgentState):
    skills_dir = "skills"
    active_skills = []
    
    if not os.path.exists(skills_dir):
        return {"active_skills": []}
        
    for filename in os.listdir(skills_dir):
        if filename.endswith(".yaml") or filename.endswith(".yml"):
            with open(os.path.join(skills_dir, filename), "r") as f:
                try:
                    skill_data = yaml.safe_load(f)
                    # For MVP, we'll just format the skill as a string for the prompt
                    skill_desc = f"Skill: {skill_data.get('name')}\nDescription: {skill_data.get('description')}\nRules: {skill_data.get('actions')}"
                    active_skills.append(skill_desc)
                except Exception as e:
                    print(f"Error loading skill {filename}: {e}")
                    
    return {"active_skills": active_skills}
