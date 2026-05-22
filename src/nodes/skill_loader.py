import os
from typing import Any

import yaml
from pydantic import BaseModel, Field, model_validator

from src.logger import get_logger
from src.state import AgentState

logger = get_logger("skill_loader")

# 프로세스 레벨 인메모리 인덱스 캐시 (mcp_loader의 _tools_cache와 동일 패턴)
_skill_index: dict | None = None


# ---------------------------------------------------------------------------
# Pydantic 스키마
# ---------------------------------------------------------------------------

class TriggerCondition(BaseModel):
    intents: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    match_all: bool = False


class SkillPolicy(BaseModel):
    forbidden_tools: list[str] = Field(default_factory=list)
    required_comment: bool = False
    constraints: list[str] = Field(default_factory=list)


class SkillSchema(BaseModel):
    name: str
    description: str = ""
    trigger_conditions: TriggerCondition = Field(default_factory=TriggerCondition)
    priority: int = 0
    body: str = ""
    rules: list[dict] = Field(default_factory=list)
    policy: SkillPolicy = Field(default_factory=SkillPolicy)

    # 레거시 필드 — 하위 호환 유지, model_validator에서 trigger_conditions로 병합
    intent_tags: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    match_all_intents: bool = False
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalise(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        # tags → keywords fallback
        if not data.get("keywords") and data.get("tags"):
            data = {**data, "keywords": data["tags"]}
        # 레거시 필드 → trigger_conditions 정규화
        if "trigger_conditions" not in data:
            data = {**data, "trigger_conditions": {
                "intents": data.get("intent_tags") or [],
                "keywords": data.get("keywords") or [],
                "match_all": bool(data.get("match_all_intents", False)),
            }}
        return data


# ---------------------------------------------------------------------------
# 파일 파싱
# ---------------------------------------------------------------------------

def _load_skill_md(path: str) -> dict | None:
    """SKILL.md (Claude Code 포맷) 파싱: YAML 프론트매터 + 마크다운 본문."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    if not content.startswith("---"):
        return None
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None

    meta = yaml.safe_load(parts[1]) or {}
    body = parts[2].strip()
    if not meta.get("name"):
        return None

    # agents/*.yaml → policy 읽기 (프론트매터 미설정 필드만 보완)
    agents_dir = os.path.join(os.path.dirname(path), "agents")
    if os.path.isdir(agents_dir):
        for fname in sorted(os.listdir(agents_dir)):
            if not fname.endswith((".yaml", ".yml")):
                continue
            try:
                with open(os.path.join(agents_dir, fname), "r", encoding="utf-8") as f:
                    raw = yaml.safe_load(f) or {}
                policy = raw.get("policy", {})
                if "allow_implicit_invocation" in policy and "match_all_intents" not in meta:
                    meta["match_all_intents"] = policy["allow_implicit_invocation"]
                for key in ("intent_tags", "keywords", "priority"):
                    if key in policy and key not in meta:
                        meta[key] = policy[key]
                # policy.forbidden_tools / constraints → meta["policy"]
                skill_policy = meta.setdefault("policy", {})
                for key in ("forbidden_tools", "constraints", "required_comment"):
                    if key in policy and key not in skill_policy:
                        skill_policy[key] = policy[key]
            except Exception:
                pass

    if body:
        meta["body"] = body
    return meta


# ---------------------------------------------------------------------------
# 인덱스 빌드
# ---------------------------------------------------------------------------

def _build_index(skills_dir: str = "skills") -> dict:
    """skills/ 디렉토리의 YAML 파일과 SKILL.md 서브디렉토리를 파싱해 검색용 인덱스를 빌드한다."""
    index: dict = {"by_intent": {}, "global": [], "all": []}

    if not os.path.exists(skills_dir):
        return index

    for entry in sorted(os.listdir(skills_dir)):
        path = os.path.join(skills_dir, entry)
        raw: dict | None = None

        if os.path.isfile(path) and entry.endswith((".yaml", ".yml")):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = yaml.safe_load(f)
            except Exception as e:
                logger.warning("Failed to load skill '%s': %s", entry, e)

        elif os.path.isdir(path):
            skill_md = os.path.join(path, "SKILL.md")
            if os.path.isfile(skill_md):
                try:
                    raw = _load_skill_md(skill_md)
                except Exception as e:
                    logger.warning("Failed to load skill '%s/SKILL.md': %s", entry, e)

        if not raw or not raw.get("name"):
            continue

        try:
            skill = SkillSchema.model_validate(raw).model_dump()
        except Exception as e:
            logger.warning("Skill '%s' failed schema validation, skipping: %s", raw.get("name", entry), e)
            continue

        index["all"].append(skill)

        if skill["trigger_conditions"]["match_all"]:
            index["global"].append(skill)

        for intent in skill["trigger_conditions"]["intents"]:
            index["by_intent"].setdefault(intent, []).append(skill)

    logger.debug(
        "Skill index built: %d skills total, %d global, %d intent buckets",
        len(index["all"]), len(index["global"]), len(index["by_intent"]),
    )
    return index


# ---------------------------------------------------------------------------
# 포매팅
# ---------------------------------------------------------------------------

def _format_skill(skill: dict) -> str:
    lines = [
        f"Skill: {skill.get('name')}",
        f"Description: {skill.get('description')}",
    ]
    if skill.get("body"):
        lines.append(skill["body"])
    else:
        for rule in skill.get("rules", []):
            ctx = rule.get("context", "")
            act = rule.get("action", "")
            lines.append(f"  - [{ctx}] {act}")

    policy = skill.get("policy") or {}
    if policy.get("constraints"):
        lines.append("Policy:")
        for c in policy["constraints"]:
            lines.append(f"  - {c}")
    if policy.get("forbidden_tools"):
        lines.append(f"Forbidden tools: {', '.join(policy['forbidden_tools'])}")
    if policy.get("required_comment"):
        lines.append("Required: add a comment explaining every action taken.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# LangGraph 노드
# ---------------------------------------------------------------------------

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

    # Stage 1: trigger_conditions.intents 정확 매칭
    for skill in _skill_index["by_intent"].get(intent, []):
        if skill["name"] not in seen:
            seen.add(skill["name"])
            matched.append(skill)

    # Stage 2: trigger_conditions.keywords 포함 여부로 fallback 검색
    for skill in _skill_index["all"]:
        if skill["name"] not in seen:
            kws = skill["trigger_conditions"]["keywords"]
            if any(kw.lower() in msg_lower for kw in kws):
                seen.add(skill["name"])
                matched.append(skill)

    # Stage 3: trigger_conditions.match_all 글로벌 스킬 병합
    for skill in _skill_index["global"]:
        if skill["name"] not in seen:
            seen.add(skill["name"])
            matched.append(skill)

    # priority 내림차순 정렬 (높을수록 먼저)
    matched.sort(key=lambda s: s.get("priority", 0), reverse=True)

    names = [s.get("name") for s in matched]
    logger.info("[skill_loader] intent=%s → %d skill(s)%s", intent, len(matched), f": {names}" if names else "")
    return {"active_skills": [_format_skill(s) for s in matched]}
