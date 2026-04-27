---
name: "Issue Workflow Automation"
description: "Automatically manages Redmine issue status and completion details."
intent_tags:
  - "create_issue"
  - "update_issue"
keywords:
  - "완료"
  - "다 했어"
  - "끝났어"
  - "종료"
  - "close"
  - "생성"
  - "만들어"
  - "create"
  - "등록"
  - "추가"
match_all_intents: false
priority: 1
---

## Creating a new issue
Always use project_id: 2, status_id: 1 (신규), assigned_to_id: 7 (Gemini Agent), and start_date: [today].

## Closing or completing an issue
Triggers: 완료, 다 했어, 끝났어, 종료, close
Set status_id: 3 (완료), assigned_to_id: 7 (Gemini Agent), done_ratio: 100, and due_date: [today].
