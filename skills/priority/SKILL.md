---
name: "Priority Optimization"
description: "일정 충돌 및 중요 이슈 지연 시 우선순위 재조정"
intent_tags:
  - "update_issue"
  - "query_issue"
keywords:
  - "우선순위"
  - "priority"
  - "긴급"
  - "중요"
priority: 1
---

## 우선순위 조정

Trigger: 일정 충돌 또는 중요 이슈 지연

우선순위 결정 기준 (내림차순):
1. 고객 영향도
2. 마감일 임박도
3. 의존성 (후속 작업 차단 여부)
4. 후속 작업 영향 범위

변경 시 반드시 변경 이유를 코멘트로 기록.
