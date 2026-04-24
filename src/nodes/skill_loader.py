import os
import yaml
from src.state import AgentState

# 프로세스 레벨 인메모리 인덱스 캐시 (mcp_loader의 _tools_cache와 동일 패턴)
_skill_index: dict | None = None


def _build_index(skills_dir: str = "skills") -> dict:
    """skills/ 디렉토리의 YAML 파일을 파싱해 검색용 인덱스를 빌드한다."""
    index: dict = {"by_intent": {}, "global": [], "all": []}

    if not os.path.exists(skills_dir):
        return index

    for filename in sorted(os.listdir(skills_dir)):
        if not filename.endswith((".yaml", ".yml")):
            continue
        path = os.path.join(skills_dir, filename)
        try:
            with open(path, "r", encoding="utf-8") as f:
                skill = yaml.safe_load(f)
            if not skill or not skill.get("name"):
                continue

            index["all"].append(skill)

            if skill.get("match_all_intents"):
                index["global"].append(skill)

            for tag in skill.get("intent_tags", []):
                index["by_intent"].setdefault(tag, []).append(skill)

        except Exception as e:
            print(f"[Skills] Failed to load '{filename}': {e}")

    return index


def _format_skill(skill: dict) -> str:
    lines = [
        f"Skill: {skill.get('name')}",
        f"Description: {skill.get('description')}",
    ]
    for rule in skill.get("rules", []):
        ctx = rule.get("context", "")
        act = rule.get("action", "")
        lines.append(f"  - [{ctx}] {act}")
    return "\n".join(lines)


def skill_loader_node(state: AgentState) -> dict:
    global _skill_index
    if _skill_index is None:
        _skill_index = _build_index()

    intent = state.get("intent", "unknown")
    messages = state.get("messages") or []
    message = messages[-1].content if messages else ""
    msg_lower = message.lower()

    seen: set[str] = set()
    matched: list[dict] = []

    # Stage 1: intent_tags 정확 매칭
    for skill in _skill_index["by_intent"].get(intent, []):
        if skill["name"] not in seen:
            seen.add(skill["name"])
            matched.append(skill)

    # Stage 2: keywords 포함 여부로 fallback 검색
    for skill in _skill_index["all"]:
        if skill["name"] not in seen:
            if any(kw.lower() in msg_lower for kw in skill.get("keywords", [])):
                seen.add(skill["name"])
                matched.append(skill)

    # Stage 3: match_all_intents 글로벌 스킬 병합
    for skill in _skill_index["global"]:
        if skill["name"] not in seen:
            seen.add(skill["name"])
            matched.append(skill)

    # priority 내림차순 정렬 (높을수록 먼저)
    matched.sort(key=lambda s: s.get("priority", 0), reverse=True)

    return {"active_skills": [_format_skill(s) for s in matched]}
