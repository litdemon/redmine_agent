import json
from src.logger import get_logger
from src.state import AgentState
from src.factory.llm_factory import get_cheap_llm
from src.nodes.skill_loader import _build_index, _format_skill
from src.nodes.router import INTENT_DESCRIPTIONS, _classify_with_keywords

logger = get_logger("skill_selector")

_SYSTEM = """You are a skill selector for a task management agent.

Available intents: {intent_options}

Available skills (name: description):
{skill_list}

Given the user message, select the relevant skills and determine the intent.
Respond with JSON only, no explanation, no markdown fences:
{{"intent": "{intent_options}", "skill_names": ["name1"]}}"""

_skill_index: dict | None = None


def _get_index() -> dict:
    global _skill_index
    if _skill_index is None:
        _skill_index = _build_index()
    return _skill_index


def _keyword_fallback(message: str, index: dict) -> tuple[str, list[dict]]:
    intent = _classify_with_keywords(message)
    msg_lower = message.lower()
    seen: set[str] = set()
    matched: list[dict] = []

    for skill in index["by_intent"].get(intent, []):
        if skill["name"] not in seen:
            seen.add(skill["name"])
            matched.append(skill)

    for skill in index["all"]:
        if skill["name"] not in seen:
            kws = (skill.get("trigger_conditions") or {}).get("keywords", [])
            if any(kw.lower() in msg_lower for kw in kws):
                seen.add(skill["name"])
                matched.append(skill)

    for skill in index["global"]:
        if skill["name"] not in seen:
            seen.add(skill["name"])
            matched.append(skill)

    matched.sort(key=lambda s: s.get("priority", 0), reverse=True)
    return intent, matched


async def skill_selector_node(state: AgentState) -> dict:
    messages = state.get("messages") or []
    message = messages[-1].content if messages else ""

    index = _get_index()
    skill_list = "\n".join(
        f"- {s['name']}: {s.get('description', '')}"
        for s in index["all"]
    )

    intent = "unknown"
    matched_skills: list[dict] = []

    try:
        llm = get_cheap_llm()
        intent_options = "|".join(INTENT_DESCRIPTIONS.keys())
        prompt = _SYSTEM.format(skill_list=skill_list, intent_options=intent_options)
        response = await llm.ainvoke([
            {"role": "system", "content": prompt},
            {"role": "user", "content": message},
        ])
        raw = response.content.strip()
        if "```" in raw:
            raw = raw.split("```")[1].lstrip("json").strip()
        data = json.loads(raw)

        intent = data.get("intent", "unknown")
        if intent not in INTENT_DESCRIPTIONS:
            intent = "unknown"

        skill_names = set(data.get("skill_names") or [])
        name_map = {s["name"]: s for s in index["all"]}
        matched_skills = [name_map[n] for n in skill_names if n in name_map]
        matched_skills.sort(key=lambda s: s.get("priority", 0), reverse=True)

        logger.info("[skill_selector] intent=%s, skills=%s (llm)",
                    intent, [s["name"] for s in matched_skills])
    except Exception as e:
        logger.warning("[skill_selector] LLM failed (%s), using keyword fallback", e)
        intent, matched_skills = _keyword_fallback(message, index)
        logger.info("[skill_selector] intent=%s, skills=%s (fallback)",
                    intent, [s["name"] for s in matched_skills])

    # 활성 스킬의 policy.forbidden_tools를 합산 → tool_executor에서 실행 전 검증
    forbidden: list[str] = list({
        tool
        for s in matched_skills
        for tool in (s.get("policy") or {}).get("forbidden_tools", [])
    })

    return {
        "intent": intent,
        "active_skills": [_format_skill(s) for s in matched_skills],
        "forbidden_tools": forbidden,
    }
