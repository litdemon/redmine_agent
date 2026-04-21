Product Requirements Document

**LangGraph 기반**

**Redmine 일감 관리 Agent**

| Version | v1.0 (Draft) |
| :---- | :---- |
| **Date** | 2025 |
| **배포 환경** | Docker Compose (Single Server) |
| **LLM** | Anthropic Claude 계열 |
| **사용자** | 전챔 조직 (일반 직원 포함) |

# **1\. 배경 (Background)**

## **1.1 해결하려는 문제**

현재 조직에서 Redmine을 통해 일감(Issue)을 관리하고 있으나, 일감 생성·조회·할당·상태 변경을 위해 일번이 시스템에 직접 접근해야 하는 불편함이 존재한다. 일반 직원들은 시스템 UI 학습 비용 및 반복적인 수작업에 많은 시간을 소비하고 있다.

* 일감 생성 및 상태 업데이트를 위한 반복적 시스템 접근 (Redmine UI 직접 조작)

* 담당자 미할당/미처리 일감 누락 및 으로 인한 프로젝트 지연

* 일감 처리 뤄 및 정책이 문서화되지 않아 팀바다 일관성 없는 대응

* 프로젝트 진행 상황 파악에 필요한 통계/리포트 작성의 번거로움

## **1.2 기존 방식의 한계**

| 한계 요인 | 세부 내용 |
| :---- | :---- |
| **수동 UI 조작** | Redmine 웹 UI를 직접 조작해야 하므로 비기술 직원에게 지어 |
| **누락 발생** | 일감에 담당자 미할당 시 자동 알림 불가능 |
| **문서 분산** | 일감 처리 롤이 컨플류언스에 분산되어 표준화 불가 |
| **반복 수작업** | 주간 스프린트 리포트 등 정기적 반복 작업에 많은 시간 소비 |
| **RAG 부재** | 과거 일감 및 지식베이스 정보 활용 불가 |

# **2\. 목표 (Goals)**

## **2.1 Agent가 달성해야 하는 핵심 목표**

* 자연어 대화 인터페이스(CLI)를 통해 Redmine 일감을 생성·조회·업데이트할 수 있다

* 담당자 미할당 또는 진행 중 일감이 없는 경우 자동으로 감지하여 사용자에게 일감 생성을 안내한다

* YAML 기반 Skills 시스템으로 일감 처리 롤을 코드 변경 없이 확장할 수 있다

* MCP 설정 파일에서 외부 툴을 동적으로 로드하여 새로운 기능을 재시작 없이 추가할 수 있다

* Qdrant RAG를 통해 과거 일감 패턴 및 지식베이스 기반의 지능형 잡문 응답을 제공한다

## **2.2 성공 기준**

| 성공 기준 | 정의 |
| :---- | :---- |
| **일감 자동 관리** | 자연어 질의만으로 Redmine 일감 CRUD 완료 가능 |
| **누락 알림** | 미할당/미죄리 일감 감지 후 실시간 안내 |
| **Skills 확장성** | YAML 파일 추가만으로 새로운 롤 적용 가능 |
| **MCP 동적 로딩** | 설정 파일 변경 후 재시작으로 새 툴 활성화 |
| **RAG 존재** | Qdrant에 문서 저장 및 스마트 검색 제공 |
| **정확도 우선** | 응답 속도보다 정확한 일감 처리 정보 제공 |

# **3\. 범위 (Scope)**

## **3.1 포함 기능**

* Redmine DB 직접 접근 (PostgreSQL/MySQL) 연동

* 일감 CRUD: 생성, 조회, 상태 변경, 담당자 할당

* 미할당/미죄리 일감 감지 및 사용자 알림

* MCP 설정 파일(YAML) 기반 툴 동적 로드

* Skills(.py) 로드 및 실행 \- 일감 처리 롤 적용

* Skills 생성 기능 (Agent가 새 Skill 파일 작성)

* Self-hosted Qdrant RAG \- 문서 저장(Ingest) 및 지식 검색(Retrieve)

* LangGraph 기반 다중 노드 상태 머신

* Anthropic Claude 계열 LLM 연동

* Docker Compose 기반 실행 환경

## **3.2 제외 기능 (Out of Scope)**

* 웹 UI / 챗봇 프론트엔드 (추후 확장 가능)

* Redmine REST API 연동 (현재 DB 직접 접근만 지원)

* 멀티 테넌트 환경 및 Kubernetes 배포

* 이메일/SMS 푸시 알림 (현재 CLI 알림만 제공)

* Redmine 플러그인 개발

# **4\. 사용자 시나리오 (User Scenarios)**

## **4.1 시나리오 A: 일감 생성 요청**

| 단계 | 세부 사항 |
| :---- | :---- |
| **1\. 사용자 입력** | "API 얰결 오류 수정해줘. 마감일 5일, 새백 담당" |
| **2\. 상태 업데이트** | Agent가 의도 파악 → Skills에서 일감 템플릿 로드 |
| **3\. RAG 검색** | Qdrant에서 유사 일감 패턴 조회 → 우선순위/기간 추출 |
| **4\. DB 쓰기** | Redmine DB에 새 일감 INSERT 및 담당자 할당 |
| **5\. 응답** | "\#1234 일감을 생성했습니다. 마감일 12/05, 새백 담당" |

## **4.2 시나리오 B: 미할당 일감 감지 및 알림**

| 단계 | 세부 사항 |
| :---- | :---- |
| **1\. 스케줄랬 트리거** | 주기적(N분 간격) 자동 실행 또는 사용자 요청 |
| **2\. DB 스캔** | Redmine DB에서 할당된 사람 없거나 상태가 NEW인 일감 조회 |
| **3\. 판단 로직** | Skills의 롤 정의 기반으로 알림 필요 여부 판단 |
| **4\. 알림 출력** | CLI에 "미할당 일감 3개 발견 — 생성하시겠습니까?" 출력 |
| **5\. 사용자 확인** | 사용자 승인 시 일감 자동 생성 진행 |

## **4.3 시나리오 C: Skills 추가**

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
| **intent** | str — 분류된 사용자 의도 (create\_issue, query\_issue, 등) |
| **tool\_calls** | List\[ToolCall\] — 호출할 도구 목록 |
| **tool\_results** | List\[Any\] — 도구 실행 결과 |
| **rag\_context** | str — Qdrant에서 검색된 유사 문서 내용 |
| **active\_skills** | List\[str\] — 현재 로드된 Skills 목록 |
| **error** | Optional\[str\] — 에러 메시지 (None이면 정상) |
| **final\_answer** | Optional\[str\] — 최종 응답 텍스트 |

## **5.2 Nodes**

| Node | 역할 |
| :---- | :---- |
| **router\_node** | 사용자 입력을 분석하여 intent 분류. MCP 및 Skills 로드 상태 확인 |
| **rag\_node** | Qdrant에서 유사 문서 검색, rag\_context 갱신 |
| **skill\_loader\_node** | skills/ 디렉토리에서 YAML Skill 파일을 로드 및 적용 |
| **mcp\_loader\_node** | mcp\_config.yaml에서 MCP 서버 목록 읽기 및 툴 동적 등록 |
| **llm\_node** | Claude API 호출. tool\_calls 또는 final\_answer 생성 |
| **tool\_executor\_node** | tool\_calls 몪록 순차 실행, tool\_results 갱신 |
| **db\_node** | Redmine PostgreSQL/MySQL DB 직접 접근, 일감 CRUD 수행 |
| **alert\_node** | 미할당/미처리 일감 감지 시 CLI로 알림 출력 |
| **skill\_creator\_node** | 사용자 요청 기반으로 새 YAML Skill 파일 생성 |
| **response\_node** | final\_answer 포맷팅 후 CLI에 출력 |

## **5.3 Edges 및 종료 조건**

| Edge | 조건 |
| :---- | :---- |
| **START → router\_node** | 모든 요청의 진입점 |
| **router\_node → rag\_node** | intent가 질의 / 일감 생성일 경우 |
| **router\_node → alert\_node** | 미할당 감지 스케줄 실행 시 |
| **router\_node → skill\_creator\_node** | Skill 생성 요청 시 |
| **rag\_node → llm\_node** | RAG 컨텍스트 부착 후 LLM 호출 |
| **llm\_node → tool\_executor\_node** | tool\_calls가 존재하는 경우 |
| **llm\_node → response\_node** | final\_answer가 존재하는 경우 (종료) |
| **tool\_executor\_node → db\_node** | 도구가 DB 작업인 경우 |
| **tool\_executor\_node → llm\_node** | tool\_results 반환 후 재처리 |
| **response\_node → END** | 최종 응답 출력 후 종료 |

| 휴리스틱 종료 조건 final\_answer가 채워진 경우 (response\_node 실행 후) error가 채워진 경우 (3회 재시도 후) tool\_calls 반복 회수가 최대 10회 초과하는 경우 |
| :---- |

# **6\. 기능 요구사항 (Functional Requirements)**

## **6.1 MCP 연동 (mcp\_config.yaml 기반)**

* mcp\_config.yaml 파일에 서버 URL, 인증 정보, 활성화 여부를 선언

* 시작 시 mcp\_loader\_node가 설정을 읽어 툴을 동적으로 LangGraph에 등록

* 설정 변경 후 재시작으로 새 MCP 서버 활성화

* 문서화 예시: name, url, auth\_token, enabled 필드 포함

## **6.2 Skills 시스템**

* skills/ 디렉토리의 \*.yaml 파일을 시작 시 자동 로드

* Skill 구조: name, description, trigger\_conditions, actions, priority 필드

* trigger\_conditions: issue\_type, keyword, 사용자 롤 등으로 활성화 조건 정의

* actions: 일감 생성 시 기본값 설정 (priority, assignee\_rule, 등)

* Agent가 새 Skill 생성 요청을 받으면 skill\_creator\_node가 YAML 생성 후 skills/에 저장

## **6.3 Qdrant RAG**

* Ingest: 사용자가 문서 업로드 시 청크 분할 → 임베딩 → Qdrant 저장

* Retrieve: 사용자 질의 시 유사도 검색 후 rag\_context에 추가

* 컬렉션: redmine\_issues, skills\_docs, general\_knowledge 구분

* 임베딩 모델: Anthropic 또는 OpenAI text-embedding-3-small 사용

## **6.4 Redmine DB 연동**

* 다중 DB 지원: PostgreSQL 및 MySQL 도드라이버 모두 지원

* 일감 생성: issues 테이블 INSERT (subject, description, assigned\_to\_id, priority\_id, status\_id)

* 일감 조회: assigned\_to\_id 기반 미할당/미처리 필터링

* 상태 변경: issue\_statuses 참조 후 status\_id 업데이트

* 통계 쉿: 프로젝트별 일감 수, 담당자별 완료율 집계

## **6.5 미할당/미처리 일감 알림**

* 주기적 스케줄(N분 간격) 또는 사용자 요청 시 DB 스케닝

* 미할당 일감 발견 시: 일감 목록과 함께 생성 안내 CLI 출력

* 미처리 일감 발견 시: 우선순위 분류 후 처리 권고

* Skills에 정의된 롤에 따라 알림 조건 커스터마이징 가능

## **6.6 에러 처리**

* DB 연결 실패: 에러 메시지 출력 후 3회 재시도

* LLM 호출 실패: 지수 백오프(exponential backoff) 적용

* Tool 실행 실패: error 상태 갱신 후 response\_node에서 편리한 메시지 제공

* Skill 로드 실패: 유효하지 않은 YAML 파일은 건너뛰고 로그 기록

# **7\. 비기능 요구사항 (Non-Functional Requirements)**

| 항목 | 요구사항 |
| :---- | :---- |
| **응답 속도** | 정확도 우선. 단순 조회 요청 30초 이내, 복잡한 작업(RAG \+ DB) 60초 이내 목표 |
| **신뢰성** | DB 트랜잭션은 필드 검증 후에만 실행. 주요 작업에 대한 idempotency 보장 |
| **확장성** | Skills/MCP는 코드 변경 없이 파일 추가만으로 확장. 다중 LLM 백엔드 지원으로 전환 비용 최소화 |
| **보안** | DB 접속 정보는 환경 변수(.env)로 관리. API Key는 절대 코드에 하드코딩 금지 |
| **로그/관측성** | 모든 LLM 호출 및 Tool 실행 로그 기록. LangSmith 또는 진단 로그 디렉토리 적재 |
| **배포** | Docker Compose 싱글 서버. agent, qdrant, db\_proxy 컨테이너로 구성 |
| **스키마 변경** | Redmine DB 스키마 변경 시 db\_node 욨리만 수정하면 되도록 분리설계 |

# **8\. 평가 지표 (Evaluation Metrics)**

| 지표 | 목표 기준 |
| :---- | :---- |
| **정답률** | 일감 생성/상태 변경 의도 정확 판단 ≥ 90% |
| **도구 성공률** | DB 접속, Qdrant 조회, MCP 호출 성공률 ≥ 95% |
| **미할당 감지율** | 배치 스케닝 시 미할당 일감 누락 없이 100% 감지 |
| **평균 응답 시간** | 단순 조회 30초 이내 / RAG+DB 복합 60초 이내 |
| **Skill 적용 성공률** | 로드된 Skill 가 조건에 맞게 적용되는 비율 ≥ 85% |
| **사용자 만족도** | 정성적 피드백 (주 1회 샷식 테스트) — 목표: 불편함 없음 4점/5점 이상 |
| **RAG 관련성** | Qdrant 검색 결과가 주제와 관련성 있는 문서를 반환하는 비율 ≥ 80% |
| **에러 복구율** | 도구 실패 시 재시도 후 최종 성공 비율 ≥ 90% |

# **9\. 기술 스택 및 의존성 (Tech Stack)**

| 기술 | 역할 |
| :---- | :---- |
| **LangGraph** | Agent 상태 머신 프레임워크 |
| **Anthropic Claude** | LLM 백엔드 (claude-3-5-sonnet 계열 등) |
| **Qdrant** | Self-hosted 벡터 DB (RAG) |
| **PostgreSQL / MySQL** | Redmine 데이터베이스 직접 접근 |
| **Python** | Agent 비즈니스 로직, Skills 스크립트 |
| **YAML** | MCP 설정, Skills 정의 파일 |
| **Docker Compose** | 전체 시스템 배포 (agent \+ qdrant \+ proxy) |
| **LangSmith (Optional)** | LLM 호출 트레이싱 및 관측 |

# **10\. 향후 확장 계획 (Roadmap)**

| Phase | 주요 범위 |
| :---- | :---- |
| **Phase 1 (MVP)** | CLI 기반 일감 CRUD \+ 미할당 알림 \+ 기본 Skills |
| **Phase 2** | Qdrant RAG 연동 \+ Skill 자동 생성 \+ MCP 동적 로드 |
| **Phase 3** | 웹 UI (Chat봇) 프론트엔드 추가 |
| **Phase 4** | 이슈 통계 리포트 대시보드 \+ Slack 알림 연동 |
| **Phase 5** | Kubernetes 전환 및 멀티 테넌트 지원 |

*— END OF DOCUMENT —*