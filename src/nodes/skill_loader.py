import os
import yaml
from src.logger import get_logger
from src.state import AgentState

logger = get_logger("skill_loader")

# 프로세스 레벨 인메모리 인덱스 캐시 (mcp_loader의 _tools_cache와 동일 패턴)
_skill_index: dict | None = None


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
                    policy = (yaml.safe_load(f) or {}).get("policy", {})
                if "allow_implicit_invocation" in policy and "match_all_intents" not in meta:
                    meta["match_all_intents"] = policy["allow_implicit_invocation"]
                for key in ("intent_tags", "keywords", "priority"):
                    if key in policy and key not in meta:
                        meta[key] = policy[key]
            except Exception:
                pass

    # tags → keywords fallback (LangChain 커뮤니티 관례 호환)
    if "keywords" not in meta and meta.get("tags"):
        meta["keywords"] = meta["tags"]

    if body:
        meta["body"] = body
    return meta


def _build_index(skills_dir: str = "skills") -> dict:
    """skills/ 디렉토리의 YAML 파일과 SKILL.md 서브디렉토리를 파싱해 검색용 인덱스를 빌드한다."""
    index: dict = {"by_intent": {}, "global": [], "all": []}

    if not os.path.exists(skills_dir):
        return index

    for entry in sorted(os.listdir(skills_dir)):
        path = os.path.join(skills_dir, entry)
        skill = None

        if os.path.isfile(path) and entry.endswith((".yaml", ".yml")):
            # 레거시 YAML 포맷
            try:
                with open(path, "r", encoding="utf-8") as f:
                    skill = yaml.safe_load(f)
            except Exception as e:
                logger.warning("Failed to load skill '%s': %s", entry, e)

        elif os.path.isdir(path):
            # Claude Code 포맷: 서브디렉토리 내 SKILL.md
            skill_md = os.path.join(path, "SKILL.md")
            if os.path.isfile(skill_md):
                try:
                    skill = _load_skill_md(skill_md)
                except Exception as e:
                    logger.warning("Failed to load skill '%s/SKILL.md': %s", entry, e)

        if not skill or not skill.get("name"):
            continue

        index["all"].append(skill)

        if skill.get("match_all_intents"):
            index["global"].append(skill)

        for tag in skill.get("intent_tags", []):
            index["by_intent"].setdefault(tag, []).append(skill)

    logger.debug(
        "Skill index built: %d skills total, %d global, %d intent buckets",
        len(index["all"]), len(index["global"]), len(index["by_intent"]),
    )
    return index


def _format_skill(skill: dict) -> str:
    lines = [
        f"Skill: {skill.get('name')}",
        f"Description: {skill.get('description')}",
    ]
    if skill.get("body"):
        # SKILL.md 마크다운 본문 우선 사용
        lines.append(skill["body"])
    else:
        # 레거시 YAML rules 배열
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

    names = [s.get("name") for s in matched]
    logger.info("[skill_loader] intent=%s → %d skill(s)%s", intent, len(matched), f": {names}" if names else "")
    return {"active_skills": [_format_skill(s) for s in matched]}
