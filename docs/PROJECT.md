# Redmine Task Management Agent — Project Guide

AI 기반 Redmine 태스크 관리 에이전트. 자연어로 Redmine 이슈를 생성·조회·업데이트하며, LangGraph 상태 머신으로 구현됩니다.

---

## Core Tech Stack

- **Framework:** LangGraph (State Machine), LangChain
- **LLMs:** Google Gemini, Anthropic Claude, Groq (라우팅용 cheap LLM)
- **MCP:** 외부 도구 연동 — Redmine (`@chspower1/mcp-for-redmine`), Memory
- **RAG:** Qdrant Vector DB — 과거 이슈·문서 기반 컨텍스트 검색
- **DB:** SQLAlchemy — 스케줄 job 저장 (`src/scheduler.py`)
- **Skills:** YAML 기반 비즈니스 로직 확장

---

## Architecture & Logic Flow

`src/agent.py`에 정의된 LangGraph 그래프가 아래 순서로 실행됩니다.

1. **Skill Selector** (`src/nodes/skill_selector.py`)
   Cheap LLM 호출 → 사용자 intent 분류 + `skills/*.yaml`에서 관련 스킬 선택.
   `check_unassigned` intent는 Alert 노드로 바로 라우팅.

2. **MCP Loader** (`src/nodes/mcp_loader.py`)
   `config/mcp.json` 기반으로 가용 도구 목록을 로드·캐싱 (프로세스 레벨).
   `tool_registry` / `tool_definitions` / `tool_mapping`을 AgentState에 저장.

3. **Tool Selector** (`src/nodes/tool_selector.py`)
   Cheap LLM 호출 → 전체 도구 목록에서 현재 intent에 필요한 도구만 필터링.

4. **LLM** (`src/nodes/llm.py`)
   Full LLM 호출 → 선택된 도구로 tool call 생성 또는 최종 답변 반환.

5. **Tool Executor** (`src/nodes/tool_executor.py`)
   Built-in 도구(`src/tools/`)와 MCP 도구 실행.
   MCP 세션 풀 유지 (프로세스 레벨 캐싱, 재연결 시 1회 retry).
   Skill policy의 `forbidden_tools`를 실행 전 검사.
   Tool call이 있으면 LLM으로 재진입 — 없을 때까지 반복.

6. **Alert** (`src/nodes/alert.py`)
   `check_unassigned` 프로액티브 태스크 처리. LLM을 거치지 않고 종료.

---

## Key Components

### Skills System
`skills/` 디렉터리의 YAML 또는 `SKILL.md` 파일로 에이전트 동작을 코드 변경 없이 확장.

```yaml
# 예시 스키마
name: Daily Reporting
description: 일일 보고 스킬
trigger_conditions:
  intents: [query_issue]
  keywords: [보고, 리포트]
  match_all: false
policy:
  forbidden_tools: [issues_delete]
  required_comment: true
```

Pydantic v2 (`SkillSchema`)로 로드 시 스키마 검증. 유효하지 않은 파일은 스킵.

### RAG (Retrieval-Augmented Generation)
Qdrant를 사용해 과거 이슈·문서를 벡터 검색. 에이전트가 관련 히스토리를 참조해 더 정확한 답변 생성.

### MCP (Model Context Protocol)
`config/mcp.json`에서 서버 목록 관리. 각 서버 도구는 `{server_name}__{tool_name}` 형태로 네임스페이싱.
동일 네임스페이스 충돌 시 startup 단계에서 `RuntimeError` — 운영자가 서버 이름 충돌을 반드시 해결해야 기동.

---

## Development Guidelines

### 기능 추가
- **노드:** `src/nodes/`에 추가 후 `src/agent.py` 그래프에 연결.
- **Built-in 도구:** `src/tools/`에 추가 후 `tool_executor.py`의 `BUILTIN_TOOLS`에 등록.
- **외부 도구:** `config/mcp.json`에 MCP 서버 등록.
- **비즈니스 규칙:** `skills/`에 YAML 추가 (코드 변경 불필요).

### State 관리
모든 데이터는 `src/state.py`의 `AgentState`에 유지.
`messages` 리스트는 `add_messages` reducer로 관리 (LangGraph 내장).

### Redmine 연동
MCP (`redmine-mcp`) 우선 사용. 직접 DB 접근(SQLAlchemy)은 스케줄링 job에만 한정.

---

## Setup & Commands

```bash
# 설치
pip install -r requirements.txt
cp .env.example .env  # API 키, Redmine 자격증명 입력

# 실행
python3 app.py                 # CLI 모드 (기본)
python3 app.py --mode server   # FastAPI 서버 모드
python3 app.py --mode setup    # 대화형 설정 가이드

# 테스트
pytest
pytest tests/test_integration.py
```

### 주요 환경변수

| 변수 | 설명 |
|------|------|
| `LLM_PROVIDER` | `google` / `anthropic` |
| `LLM_MODEL` | 사용할 모델명 |
| `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` | LLM API 키 |
| `REDMINE_URL` | Redmine 서버 URL |
| `REDMINE_API_KEY` | Redmine API 키 |
| `SERVER_PORT` | FastAPI 포트 (기본 8000) |

---

## Directory Structure

```
src/
├── agent.py          # LangGraph 그래프 정의 (create_agent)
├── state.py          # AgentState TypedDict
├── nodes/            # 그래프 노드 (skill_selector, mcp_loader, llm, tool_executor, ...)
├── tools/            # Built-in 도구 구현
├── factory/          # LLM provider 팩토리
├── domains/          # 도메인 어댑터 (Redmine 등)
skills/               # YAML/SKILL.md 스킬 파일
config/               # mcp.json, 시스템 프롬프트
docs/                 # 프로젝트 가이드, PRD
tests/                # 유닛·통합 테스트
```
