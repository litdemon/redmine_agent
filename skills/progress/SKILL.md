---
name: "Progress Tracking"
description: "진행 상태에서 N일 이상 업데이트 없는 이슈 탐지"
intent_tags:
  - "query_issue"
  - "update_issue"
keywords:
  - "진행"
  - "정체"
  - "업데이트"
  - "stagnation"
  - "progress"
priority: 1
---

## 진행 상태 추적

Trigger: status = 진행 AND 최근 업데이트 없음 (기준: 2~3일)

1. 진행 여부 확인 요청 코멘트 작성
2. 응답에 따라:
   - 계속 진행 → 상태 유지, 예상 완료일 업데이트
   - 막힘 → `BLOCKED`로 분류 후 Blocker Management 적용
   - 완료 → 상태 전환 처리
