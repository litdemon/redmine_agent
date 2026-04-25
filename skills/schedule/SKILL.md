---
name: "Schedule Monitoring"
description: "마감일 초과 및 당일 마감 이슈 감지 및 처리"
intent_tags:
  - "query_issue"
  - "update_issue"
keywords:
  - "마감"
  - "지연"
  - "기한"
  - "일정"
  - "deadline"
  - "overdue"
priority: 2
---

## 일정 관리

Trigger: due_date < today 또는 due_date = today

1. 지연 이슈 → `SCHEDULE` 분류 표시
2. 우선순위 상향 검토
3. 일정 재조정 필요 시 담당자에게 요청 코멘트 작성
4. 로드맵 충돌 여부 확인
