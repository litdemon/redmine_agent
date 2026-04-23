Product Requirements Document

**LangGraph 기반**

**Redmine 일감 관리 Agent**

| Version | v0.2 (In Progress) |
| :---- | :---- |
| **Date** | 2026-04 |
| **배포 환경** | Docker Compose (Single Server) |
| **LLM** | Google Gemini / Anthropic Claude (멀티 LLM 지원) |
| **라우터 LLM** | Groq llama-3.1-8b-instant (빠른 의도 분류) |
| **사용자** | 전챔 조직 (일반 직원 포함) |

# **1\. 배경 (Background)**

## **1.1 해결하려는 문제**

현재 조직에서 Redmine을 통해 일감(Issue)을 관리하고 있으나, 일감 생성·조회·할당·상태 변경을 위해 일반인이 시스템에 직접 접근해야 하는 불편함이 존재한다. 일반 직원들은 시스템 UI 학습 비용 및 반복적인 수작업에 많은 시간을 소비하고 있다.

* 일감 생성 및 상태 업데이트를 위한 반복적 시스템 접근 (Redmine UI 직접 조작)

* 담당자 미할당/미처리 일감 누락으로 인한 프로젝트 지연

* 일감 처리 룰 및 정책이 문서화되지 않아 팀마다 일관성 없는 대응

* 프로젝트 진행 상황 파악에 필요한 통계/리포트 작성의 번거로움

## **1.2 기존 방식의 한계**

| 한계 요인 | 세부 내용 |
| :---- | :---- |
| **수동 UI 조작** | Redmine 웹 UI를 직접 조작해야 하므로 비기술 직원에게 부담 |
| **누락 발생** | 일감에 담당자 미할당 시 자동 알림 불가능 |
| **문서 분산** | 일감 처리 룰이 컨플류언스에 분산되어 표준화 불가 |
| **반복 수작업** | 주간 스프린트 리포트 등 정기적 반복 작업에 많은 시간 소비 |
| **RAG 부재** | 과거 일감 및 지식베이스 정보 활용 불가 |

# **2\. 목표 (Goals)**

## **2.1 Agent가 달성해야 하는 핵심 목표**

* 자연어 대화 인터페이스(CLI / REST API)를 통해 Redmine 일감을 생성·조회·업데이트할 수 있다

* 담당자 미할당 또는 진행 중 일감이 없는 경우 자동으로 감지하여 사용자에게 일감 생성을 안내한다

* YAML 기반 Skills 시스템으로 일감 처리 룰을 코드 변경 없이 확장할 수 있다

* MCP 설정 파일에서 외부 툴을 동적으로 로드하여 새로운 기능을 재시작 없이 추가할 수 있다

* Qdrant RAG를 통해 과거 일감 패턴 및 지식베이스 기반의 지능형 질문 응답을 제공한다

## **2.2 성공 기준**

| 성공 기준 | 정의 |
| :---- | :---- |
| **일감 자동 관리** | 자연어 질의만으로 Redmine 일감 CRUD 완료 가능 |
| **누락 알림** | 미할당/미처리 일감 감지 후 실시간 안내 |
| **Skills 확장성** | YAML 파일 추가만으로 새로운 룰 적용 가능 |
| **MCP 동적 로딩** | 설정 파일 변경 후 재시작으로 새 툴 활성화 |
| **RAG 존재** | Qdrant에 문서 저장 및 스마트 검색 제공 |
| **정확도 우선** | 응답 속도보다 정확한 일감 처리 정보 제공 |

# **3\. 범위 (Scope)**

## **3.1 포함 기능**

* Redmine REST API 연동 (MCP 서버 경유 — `@chspower1/mcp-for-redmine`)

* 일감 CRUD: 생성, 조회(목록/단건), 상태 변경, 담당자 할당

* 미할당/미처리 일감 감지 및 사용자 알림

* MCP 설정 파일(YAML) 기반 툴 동적 로드

* Skills(.yaml) 로드 및 실행 — 일감 처리 룰 적용

* Skills 생성 기능 (Agent가 새 Skill 파일 작성)

* Self-hosted Qdrant RAG — 문서 저장(Ingest) 및 지식 검색(Retrieve)

* LangGraph 기반 다중 노드 상태 머신

* Google Gemini / Anthropic Claude 멀티 LLM 지원

* Groq LLM 기반 빠른 의도 분류 라우터 (키워드 fallback 포함)

* FastAPI 서버 — REST `/prompt` 엔드포인트 및 Redmine Webhook 수신

* APScheduler 기반 정기 보고 (매일 09:00)

* Docker Compose 기반 실행 환경

## **3.2 제외 기능 (Out of Scope)**

* 웹 UI / 챗봇 프론트엔드 (추후 확장 가능)

* Redmine DB 직접 접근 (PostgreSQL/MySQL) — REST API + MCP 경유로 대체

* 멀티 테넌트 환경 및 Kubernetes 배포

* 이메일/SMS 푸시 알림 (현재 CLI 및 REST 응답만 제공)

* Redmine 플러그인 개발

# **4\. 사용자 시나리오 (User Scenarios)**

## **4.1 시나리오 A: 일감 생성 요청**

| 단계 | 세부 사항 |
| :---- | :---- |
| **1\. 사용자 입력** | "API 연결 오류 수정해줘. 마감일 5일, 새백 담당" |
| **2\. 의도 분류** | Groq LLM이 `create_issue` 의도 분류 |
| **3\. Skills 로드** | skill\_loader\_node가 YAML Skills에서 일감 템플릿 로드 |
| **4\. RAG 검색** | Qdrant에서 유사 일감 패턴 조회 → 우선순위/기간 추출 |
| **5\. MCP 도구 호출** | `issues_create` MCP 도구로 Redmine에 일감 생성 |
| **6\. 응답** | "\#1234 일감을 생성했습니다. 마감일 12/05, 새백 담당" |

## **4.2 시나리오 B: 미할당 일감 감지 및 알림**

| 단계 | 세부 사항 |
| :---- | :---- |
| **1\. 스케줄러 트리거** | 주기적(09:00) 자동 실행 또는 사용자 요청 |
| **2\. API 스캔** | Redmine API에서 할당된 사람 없거나 상태가 신규인 일감 조회 |
| **3\. 판단 로직** | Skills의 룰 정의 기반으로 알림 필요 여부 판단 |
| **4\. 알림 출력** | CLI / REST 응답에 "미할당 일감 3개 발견" 출력 |
| **5\. 후속 처리** | 일감별 담당자 지정 및 상태 변경 수행 |

## **4.3 시나리오 C: PM 역할 — 일감 내용 검토 후 조치**

| 단계 | 세부 사항 |
| :---- | :---- |
| **1\. 사용자 요청** | "프로젝트 2번 신규 일감들 검토하고 진행으로 바꿔줘" |
| **2\. 목록 조회** | `issues_list`로 해당 프로젝트 신규 일감 목록 조회 |
| **3\. 상세 열람** | `issues_show`로 각 일감 내용 확인 |
| **4\. 상태 변경** | `issues_update`로 상태 변경 + notes(이력) 기록 |
| **5\. 응답** | "3개 일감을 진행 상태로 변경했습니다. 이력 기록 완료." |

## **4.4 시나리오 D: Skills 추가**

| 단계 | 세부 사항 |
| :---- | :---- |
| **1\. 사용자 요청** | "버그 티켓 일감은 심각도를 항상 Critical로 설정해줘" |
| **2\. Skill 생성** | Agent가 YAML Skill 파일 작성 후 skills/ 디렉토리에 저장 |
| **3\. 백테스트** | 새 Skill이 적용되는지 테스트 일감으로 확인 |
| **4\. 적용 확인** | "bug\_ticket\_rule Skill을 추가했습니다. 이후 버그 일감에 자동 적용됩니다" |

# **5\. 아키텍처 (Architecture)**

## **5.1 State 정의**

LangGraph의 AgentState는 다음 필드를 포함한 TypedDict로 정의한다.

| State 필드 | 타입 / 설명 |
| :---- | :---- |
| **messages** | List\[BaseMessage\] — 전체 대화 히스토리 (HumanMessage, AIMessage 등) |
| **user\_id** | str — 현재 로그인 사용자 ID (Redmine user\_id 연동) |
| **intent** | str — 분류된 사용자 의도 (create\_issue, query\_issue, read\_issue, update\_issue, check\_unassigned, unknown) |
| **tool\_calls** | List\[ToolCall\] — 호출할 도구 목록 |
| **tool\_results** | List\[Any\] — 도구 실행 결과 |
| **rag\_context** | str — Qdrant에서 검색된 유사 문서 내용 |
| **active\_skills** | List\[str\] — 현재 로드된 Skills 목록 |
| **error** | Optional\[str\] — 에러 메시지 (None이면 정상) |
| **final\_answer** | Optional\[str\] — 최종 응답 텍스트 |

## **5.2 Nodes**

| Node | 역할 | 구현 상태 |
| :---- | :---- | :---- |
| **router\_node** | Groq LLM으로 의도 분류 (키워드 fallback 포함). 6가지 intent 지원 | ✅ 완료 |
| **rag\_node** | Qdrant에서 유사 문서 검색, rag\_context 갱신 | ⚠️ MVP (시뮬레이션) |
| **skill\_loader\_node** | skills/ 디렉토리에서 YAML Skill 파일을 로드 및 프롬프트 주입 | ✅ 완료 |
| **mcp\_loader\_node** | mcp\_config.yaml에서 MCP 서버 목록 읽기 및 활성화된 서버 기록 | ⚠️ MVP (동적 바인딩 미완성) |
| **llm\_node** | Google Gemini / Anthropic Claude API 호출. tool\_calls 또는 final\_answer 생성 | ✅ 완료 |
| **tool\_executor\_node** | MCP 도구 및 내장 도구 실행, tool\_results 갱신 | ✅ 완료 |
| **alert\_node** | Redmine API로 미할당/미처리 일감 감지 후 알림 생성 | ✅ 완료 |
| **skill\_creator\_node** | 사용자 요청 기반으로 새 YAML Skill 파일 생성 | ⚠️ 스텁 (미구현) |

## **5.3 Edges 및 종료 조건**

| Edge | 조건 |
| :---- | :---- |
| **START → router\_node** | 모든 요청의 진입점 |
| **router\_node → rag\_node** | intent가 create\_issue / query\_issue / read\_issue / update\_issue / unknown인 경우 |
| **router\_node → alert\_node** | intent가 check\_unassigned인 경우 |
| **rag\_node → skill\_loader\_node** | RAG 컨텍스트 부착 후 |
| **skill\_loader\_node → mcp\_loader\_node** | Skills 로드 후 |
| **mcp\_loader\_node → llm\_node** | MCP 서버 정보 추가 후 LLM 호출 |
| **llm\_node → tool\_executor\_node** | tool\_calls가 존재하는 경우 |
| **llm\_node → END** | final\_answer가 존재하는 경우 (종료) |
| **tool\_executor\_node → llm\_node** | tool\_results 반환 후 재처리 |
| **alert\_node → END** | 미할당 알림 출력 후 종료 |

| 휴리스틱 종료 조건: final\_answer가 채워진 경우 / error가 채워진 경우 (3회 재시도 후) / tool\_calls 반복 횟수가 최대 10회 초과하는 경우 |
| :---- |

# **6\. 기능 요구사항 (Functional Requirements)**

## **6.1 MCP 연동 (mcp\_config.yaml 기반)**

* mcp\_config.yaml 파일에 서버 command, args, env, enabled 필드를 선언

* `@chspower1/mcp-for-redmine` MCP 서버를 통해 Redmine REST API 접근

* 지원 도구: `issues_list`, `issues_create`, `issues_show`, `issues_update`

* 시작 시 mcp\_loader\_node가 설정을 읽어 활성화된 서버 목록을 기록

* TODO(v0.2): fetch\_mcp\_tools()를 통해 MCP 서버의 전체 도구 목록을 LLM에 동적 바인딩

## **6.2 Skills 시스템**

* skills/ 디렉토리의 \*.yaml 파일을 시작 시 자동 로드

* Skill 구조: name, description, trigger\_conditions, actions, priority 필드

* trigger\_conditions: issue\_type, keyword, 사용자 룰 등으로 활성화 조건 정의

* actions: 일감 생성 시 기본값 설정 (priority, assignee\_rule 등)

* Agent가 새 Skill 생성 요청을 받으면 skill\_creator\_node가 YAML 생성 후 skills/에 저장 (TODO: v0.2)

## **6.3 Qdrant RAG**

* Ingest: 사용자가 문서 업로드 시 청크 분할 → 임베딩 → Qdrant 저장 (TODO: v0.3)

* Retrieve: 사용자 질의 시 유사도 검색 후 rag\_context에 추가

* 컬렉션: redmine\_issues, skills\_docs, general\_knowledge 구분

* 임베딩 모델: Google text-embedding 또는 OpenAI text-embedding-3-small 사용

* 현재 상태: Qdrant 연결 실패 시 빈 컨텍스트로 graceful degradation

## **6.4 Redmine REST API 연동**

* MCP 서버(`@chspower1/mcp-for-redmine`)를 통해 Redmine REST API 접근

* 일감 생성: `issues_create` 도구 (subject, description, project\_id, assigned\_to\_id)

* 일감 조회(목록): `issues_list` 도구 (project\_id, status\_id 필터)

* 일감 조회(단건): `issues_show` 도구 (issue\_id — 설명, 상태, 담당자, 이력 포함)

* 상태 변경: `issues_update` 도구 (status\_id, assigned\_to\_id, done\_ratio, notes)

* 미할당 이슈 감지: redminelib을 통한 Redmine API 직접 호출 (alert\_node)

## **6.5 미할당/미처리 일감 알림**

* 매일 09:00 APScheduler 자동 실행 또는 사용자 요청 시 Redmine API 스캔

* 미할당 일감 발견 시: 일감 목록과 함께 생성 안내 CLI 출력

* 미처리 일감 발견 시: 우선순위 분류 후 처리 권고

* Skills에 정의된 룰에 따라 알림 조건 커스터마이징 가능

## **6.6 FastAPI 서버**

* `POST /prompt` — 자연어 프롬프트 수신 → Agent 실행 → 응답 반환

* `POST /webhook/redmine` — Redmine 이슈 생성(opened)/수정(updated)/완료(closed) 이벤트 수신

* `GET /health` — 서버 상태 및 스케줄 작업 목록 반환

## **6.7 에러 처리**

* LLM 호출 실패: 지수 백오프(exponential backoff) 적용

* MCP 도구 실행 실패: error 상태 갱신 후 사용자에게 편리한 메시지 제공

* Skill 로드 실패: 유효하지 않은 YAML 파일은 건너뛰고 로그 기록

* Qdrant 연결 실패: 빈 rag\_context로 graceful degradation

# **7\. 비기능 요구사항 (Non-Functional Requirements)**

| 항목 | 요구사항 |
| :---- | :---- |
| **응답 속도** | 정확도 우선. 단순 조회 요청 30초 이내, 복잡한 작업(RAG + MCP) 60초 이내 목표 |
| **신뢰성** | MCP 도구 호출 전 파라미터 검증. 주요 작업에 대한 idempotency 보장 |
| **확장성** | Skills/MCP는 코드 변경 없이 파일 추가만으로 확장. 다중 LLM 백엔드 지원으로 전환 비용 최소화 |
| **보안** | Redmine API Key, LLM API Key는 환경 변수(.env)로 관리. 코드에 하드코딩 금지 |
| **로그/관측성** | 모든 LLM 호출 및 Tool 실행 로그 기록. LangSmith 또는 표준 로깅 디렉토리 적재 |
| **배포** | Docker Compose 싱글 서버. agent, qdrant 컨테이너로 구성 |
| **테스트** | 단위 테스트(pytest) 및 통합 테스트 유지. 코드 변경 시 전체 테스트 통과 필수 |

# **8\. 평가 지표 (Evaluation Metrics)**

| 지표 | 목표 기준 |
| :---- | :---- |
| **정답률** | 일감 생성/상태 변경 의도 정확 판단 ≥ 90% |
| **도구 성공률** | Redmine API, Qdrant 조회, MCP 호출 성공률 ≥ 95% |
| **미할당 감지율** | 배치 스캔 시 미할당 일감 누락 없이 100% 감지 |
| **평균 응답 시간** | 단순 조회 30초 이내 / RAG+MCP 복합 60초 이내 |
| **Skill 적용 성공률** | 로드된 Skill이 조건에 맞게 적용되는 비율 ≥ 85% |
| **사용자 만족도** | 정성적 피드백 (주 1회 샷식 테스트) — 목표: 불편함 없음 4점/5점 이상 |
| **RAG 관련성** | Qdrant 검색 결과가 주제와 관련성 있는 문서를 반환하는 비율 ≥ 80% |
| **에러 복구율** | 도구 실패 시 재시도 후 최종 성공 비율 ≥ 90% |

# **9\. 기술 스택 및 의존성 (Tech Stack)**

| 기술 | 역할 |
| :---- | :---- |
| **LangGraph** | Agent 상태 머신 프레임워크 |
| **Google Gemini** | LLM 백엔드 (gemini-2.0-flash 등) — 기본값 |
| **Anthropic Claude** | LLM 백엔드 (claude-3-5-sonnet 등) — 대안 |
| **Groq** | 빠른 의도 분류 라우터 LLM (llama-3.1-8b-instant) |
| **Qdrant** | Self-hosted 벡터 DB (RAG) |
| **FastAPI + uvicorn** | REST API 서버 |
| **APScheduler** | 정기 작업 스케줄러 (SQLite jobstore) |
| **MCP (`@chspower1/mcp-for-redmine`)** | Redmine REST API MCP 서버 |
| **redminelib** | Redmine API 직접 호출 (alert\_node) |
| **Python 3.10** | Agent 비즈니스 로직, Skills 스크립트 |
| **YAML** | MCP 설정, Skills 정의 파일 |
| **Docker Compose** | 전체 시스템 배포 (agent + qdrant) |
| **LangSmith (Optional)** | LLM 호출 트레이싱 및 관측 |

# **10\. 버전 로드맵 (Version Roadmap)**

| 버전 | 상태 | 주요 범위 |
| :---- | :---- | :---- |
| **v0.1** | ✅ 완료 | LangGraph 기반 코어 구조, Groq 라우터, MCP Redmine CRUD(list/create/show/update), FastAPI 서버, APScheduler, Webhook |
| **v0.2** | 🔄 진행 중 | MCP 동적 도구 로드 완성, Skill Creator 노드 구현, issues\_delete 지원 |
| **v0.3** | 📋 계획 | Qdrant RAG 실제 구현 (임베딩 + Ingest + Retrieve) |
| **v1.0** | 📋 계획 | 프로덕션 안정화 — 에러 복구, 재시도 정책, 관측성(LangSmith), 통합 테스트 강화 |
| **v2.0** | 📋 계획 | 웹 UI / 챗봇 프론트엔드 추가 |
| **v3.0** | 📋 계획 | 이슈 통계 리포트 대시보드 + Slack 알림 연동 |

*— END OF DOCUMENT —*
