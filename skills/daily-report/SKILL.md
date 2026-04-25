---
name: "Daily Reporting"
description: "일일 프로젝트 현황 보고 생성"
intent_tags:
  - "query_issue"
keywords:
  - "보고"
  - "report"
  - "현황"
  - "일일"
  - "daily"
  - "요약"
  - "summary"
priority: 1
---

## 일일 보고

Trigger: 하루 1회 정기 실행 또는 요청 시

보고서 형식:
```
## 프로젝트 현황 보고 — {today}

### ✅ 완료
- #번호: 제목

### ⚠️ 지연
- #번호: 제목 (N일 초과)

### 🚨 위험
- #번호: 제목 (사유)

### 🕐 결정 대기
- #번호: 제목 (요청 내용)

### 내일 우선 작업
1. ...
```
