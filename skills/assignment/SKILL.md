---
name: "Assignment Management"
description: "담당자 없는 이슈 탐지 및 배정 처리"
intent_tags:
  - "check_unassigned"
  - "create_issue"
  - "update_issue"
keywords:
  - "담당자"
  - "미할당"
  - "배정"
  - "unassigned"
priority: 2
---

## 담당자 관리

Trigger: assignee is null

1. 적절한 담당자 추천 (기술 스택, 현재 부하 고려)
2. 즉시 배정 가능 시 → 할당 후 코멘트 기록
3. 결정 필요 시 → 임시 할당 + 코멘트로 배정 요청
