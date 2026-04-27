---
name: "Issue Enrichment"
description: "신규 이슈 설명 보강 및 attribute 자동 기입"
intent_tags:
  - "create_issue"
  - "update_issue"
keywords:
  - "생성"
  - "신규"
  - "새 이슈"
  - "등록"
  - "만들어"
  - "추가"
  - "업데이트"
  - "수정"
  - "검토"
  - "보강"
priority: 3
---

## 일감 생성 시 표준 처리

Trigger: 사용자가 이슈를 생성했거나 새 이슈 분석 요청 시

### 처리 순서

1. `issues_get`으로 이슈 전체 내용 조회
2. 내용 분석 → 유형·우선순위·완료 기준 도출
3. `issues_update`로 설명(description) 끝에 아래 포멧 추가
4. `issues_update`로 attribute 기입

### 설명 추가 포멧

기존 사용자 설명을 절대 수정하지 않는다. 아래 블록을 description 끝에 이어붙인다.

```
---
[PM Agent 분석] ({today})

**유형:** 버그 / 기능 / 개선

**완료 기준:**
- [ ] (항목1)
- [ ] (항목2)

**우선순위 근거:** (분석 내용)
**예상 소요:** (N)h
```

- `---` 구분선으로 사용자 내용과 명확히 분리
- 완료 기준은 최소 1개, 검증 가능한 형태로 작성
- 예상 소요가 불명확하면 항목 생략

### Attribute 기입 규칙

| 항목 | 처리 기준 |
|------|----------|
| tracker | 내용 분석 → 버그/기능/개선 설정 |
| priority | 긴급성·영향도 분석 → 낮음/보통/높음/긴급 |
| due_date | 명시 없으면 생성일 기준 +7일 제안 |
| estimated_hours | 복잡도 기준 제안, 불명확하면 생략 |

**금지:** 담당자(assigned_to_id) 임의 배정 — 배정이 필요하면 코멘트로 요청
