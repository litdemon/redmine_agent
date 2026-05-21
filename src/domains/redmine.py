import yaml
from src.nodes.alert import alert_node


def _load_intent_descriptions() -> dict[str, str]:
    path = "config/intents.yaml"
    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f).get("intents", {})
    except Exception:
        pass
    return {
        "create_issue":     "새 이슈/일감/티켓 생성 요청",
        "query_issue":      "이슈 목록 조회, 검색, 전체 현황 확인 요청",
        "read_issue":       "특정 이슈 번호의 상세 내용, 댓글, 진행 상황 열람 요청",
        "update_issue":     "이슈 상태 변경, 담당자 수정, 내용 업데이트 요청",
        "check_unassigned": "미할당·미처리·누락 이슈 확인 요청",
        "unknown":          "위 카테고리에 해당하지 않는 일반 대화 또는 기타 요청",
    }


class RedmineDomainAdapter:
    def extra_nodes(self):
        return {"alert": alert_node}

    def short_circuit_intents(self):
        return {"check_unassigned": "alert"}

    def intent_descriptions(self) -> dict[str, str]:
        return _load_intent_descriptions()

    def keyword_rules(self):
        return {"check_unassigned": ("미할당", "누락", "unassigned", "미처리")}
