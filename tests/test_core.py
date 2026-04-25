import os
import unittest
from unittest.mock import MagicMock, patch
from langchain_core.messages import HumanMessage

from src.state import AgentState
from src.nodes.router import router_node
from src.setup_handler import check_missing_vars


class TestRouterNode(unittest.TestCase):
    """router_node 의도 분류 테스트 (Groq LLM + 키워드 fallback)"""

    def _make_state(self, text: str) -> dict:
        return {"messages": [HumanMessage(content=text)]}

    # --- Groq 경로 (GROQ_API_KEY 설정 시) ---

    @patch.dict(os.environ, {"GROQ_API_KEY": "test-groq-key"})
    @patch("src.nodes.router._classify_with_groq")
    def test_groq_path_used_when_key_present(self, mock_groq):
        mock_groq.return_value = "create_issue"
        result = router_node(self._make_state("뭔가 만들어줘"))
        mock_groq.assert_called_once()
        self.assertEqual(result["intent"], "create_issue")

    @patch.dict(os.environ, {"GROQ_API_KEY": "test-groq-key"})
    @patch("src.nodes.router._classify_with_groq", side_effect=Exception("API error"))
    def test_groq_fallback_to_keywords_on_error(self, mock_groq):
        result = router_node(self._make_state("이슈 조회해줘"))
        mock_groq.assert_called_once()
        self.assertEqual(result["intent"], "query_issue")

    @patch.dict(os.environ, {"GROQ_API_KEY": ""})
    def test_keyword_path_used_when_no_key(self):
        result = router_node(self._make_state("일감 만들어줘"))
        self.assertEqual(result["intent"], "create_issue")

    # --- 키워드 경로 (GROQ_API_KEY 미설정) ---

    def test_create_issue_korean(self):
        self.assertEqual(router_node(self._make_state("일감 하나 만들어줘"))["intent"], "create_issue")

    def test_query_issue_korean(self):
        self.assertEqual(router_node(self._make_state("현재 이슈 조회해줘"))["intent"], "query_issue")

    def test_update_issue_korean(self):
        self.assertEqual(router_node(self._make_state("이 이슈 상태 변경해줘"))["intent"], "update_issue")

    def test_check_unassigned_korean(self):
        self.assertEqual(router_node(self._make_state("미할당 이슈 확인해줘"))["intent"], "check_unassigned")

    def test_create_issue_english(self):
        self.assertEqual(router_node(self._make_state("create new issue"))["intent"], "create_issue")

    def test_query_issue_english(self):
        self.assertEqual(router_node(self._make_state("list all issues"))["intent"], "query_issue")

    def test_update_issue_english(self):
        self.assertEqual(router_node(self._make_state("update status"))["intent"], "update_issue")

    def test_check_unassigned_english(self):
        self.assertEqual(router_node(self._make_state("check unassigned tasks"))["intent"], "check_unassigned")

    def test_unknown_intent(self):
        self.assertEqual(router_node(self._make_state("안녕하세요"))["intent"], "unknown")

    # --- read_issue: 단건 상세 조회 ---

    def test_read_issue_with_hash_number(self):
        self.assertEqual(router_node(self._make_state("#42 확인해줘"))["intent"], "read_issue")

    def test_read_issue_with_issue_number(self):
        self.assertEqual(router_node(self._make_state("이슈 15번 내용 보여줘"))["intent"], "read_issue")

    def test_read_issue_show_keyword(self):
        self.assertEqual(router_node(self._make_state("show issue details"))["intent"], "read_issue")


class TestSetupHandler(unittest.TestCase):
    """setup_handler 환경변수 검증 테스트"""

    def test_missing_vars_when_env_empty(self):
        with patch.dict(os.environ, {
            "LLM_PROVIDER": "", "LLM_MODEL": "",
            "GEMINI_API_KEY": "", "REDMINE_URL": "", "REDMINE_API_KEY": ""
        }, clear=False):
            missing = check_missing_vars()
            self.assertIn("LLM_PROVIDER", missing)

    def test_no_missing_vars_when_google_configured(self):
        with patch.dict(os.environ, {
            "LLM_PROVIDER": "google",
            "LLM_MODEL": "gemini-2.0-flash",
            "GEMINI_API_KEY": "test-key",
            "REDMINE_URL": "http://localhost:3000",
            "REDMINE_API_KEY": "test-redmine-key",
        }):
            missing = check_missing_vars()
            self.assertEqual(missing, {})

    def test_no_missing_vars_when_anthropic_configured(self):
        with patch.dict(os.environ, {
            "LLM_PROVIDER": "anthropic",
            "LLM_MODEL": "claude-3-5-sonnet-20240620",
            "ANTHROPIC_API_KEY": "test-key",
            "REDMINE_URL": "http://localhost:3000",
            "REDMINE_API_KEY": "test-redmine-key",
        }):
            missing = check_missing_vars()
            self.assertEqual(missing, {})

    def test_google_provider_requires_gemini_key(self):
        with patch.dict(os.environ, {
            "LLM_PROVIDER": "google",
            "LLM_MODEL": "gemini-2.0-flash",
            "GEMINI_API_KEY": "",          # 누락
            "GOOGLE_API_KEY": "wrong-key", # 잘못된 키 이름
            "REDMINE_URL": "http://localhost:3000",
            "REDMINE_API_KEY": "test-redmine-key",
        }):
            missing = check_missing_vars()
            self.assertIn("GEMINI_API_KEY", missing)


class TestLLMNodeWithFactory(unittest.TestCase):
    """llm_node가 실제 get_llm() 팩토리 경로를 사용하는지 검증"""

    @patch("src.nodes.llm.get_llm")
    def test_llm_node_uses_factory(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = "작업을 처리했습니다."
        mock_response.tool_calls = []
        mock_llm.bind_tools.return_value.invoke.return_value = mock_response
        mock_llm.invoke.return_value = mock_response  # mcp_tools 없을 때 직접 호출 경로
        mock_get_llm.return_value = mock_llm

        from src.nodes.llm import llm_node
        state = {
            "messages": [HumanMessage(content="테스트 요청")],
            "rag_context": "",
            "active_skills": [],
        }
        result = llm_node(state)

        mock_get_llm.assert_called_once()
        self.assertEqual(result["final_answer"], "작업을 처리했습니다.")

    @patch("src.nodes.llm.get_llm")
    def test_llm_node_tool_calls_returned(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = ""
        mock_response.tool_calls = [{"name": "issues_list", "args": {"project_id": "2"}}]
        mock_llm.bind_tools.return_value.invoke.return_value = mock_response
        mock_get_llm.return_value = mock_llm

        from src.nodes.llm import llm_node
        state = {
            "messages": [HumanMessage(content="이슈 목록 조회")],
            "rag_context": "",
            "active_skills": [],
            "intent": "query_issue",
            "mcp_tools": [
                {"server": "redmine-mcp", "name": "issues_list", "description": "", "input_schema": {}},
            ],
        }
        result = llm_node(state)

        self.assertEqual(len(result["tool_calls"]), 1)
        self.assertEqual(result["tool_calls"][0]["name"], "issues_list")


_MOCK_MCP_TOOLS = [
    {"server": "redmine-mcp", "name": "issues_list",    "description": "", "input_schema": {}},
    {"server": "redmine-mcp", "name": "issues_create",  "description": "", "input_schema": {}},
    {"server": "redmine-mcp", "name": "issues_update",  "description": "", "input_schema": {}},
    {"server": "redmine-mcp", "name": "wiki_pages_list", "description": "", "input_schema": {}},
    {"server": "memory",      "name": "search_nodes",   "description": "", "input_schema": {}},
]


class TestLLMToolFiltering(unittest.TestCase):
    """llm_node의 intent 기반 툴 필터링 검증"""

    def _make_state(self, intent: str, mcp_tools=None):
        return {
            "messages": [HumanMessage(content="테스트")],
            "rag_context": "",
            "active_skills": [],
            "intent": intent,
            "mcp_tools": mcp_tools if mcp_tools is not None else _MOCK_MCP_TOOLS,
        }

    def _bound_tool_names(self, mock_llm) -> list[str]:
        schemas = mock_llm.bind_tools.call_args[0][0]
        return [s["name"] for s in schemas]

    def _make_mock_llm(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_resp = MagicMock()
        mock_resp.content = "ok"
        mock_resp.tool_calls = []
        mock_llm.bind_tools.return_value.invoke.return_value = mock_resp
        mock_llm.invoke.return_value = mock_resp
        mock_get_llm.return_value = mock_llm
        return mock_llm

    @patch("src.nodes.llm.get_llm")
    def test_update_issue_includes_update_excludes_wiki(self, mock_get_llm):
        mock_llm = self._make_mock_llm(mock_get_llm)
        from src.nodes.llm import llm_node
        llm_node(self._make_state("update_issue"))
        names = self._bound_tool_names(mock_llm)
        self.assertIn("issues_update", names)
        self.assertNotIn("wiki_pages_list", names)

    @patch("src.nodes.llm.get_llm")
    def test_query_issue_includes_list_excludes_create(self, mock_get_llm):
        mock_llm = self._make_mock_llm(mock_get_llm)
        from src.nodes.llm import llm_node
        llm_node(self._make_state("query_issue"))
        names = self._bound_tool_names(mock_llm)
        self.assertIn("issues_list", names)
        self.assertNotIn("issues_create", names)
        self.assertNotIn("issues_update", names)

    @patch("src.nodes.llm.get_llm")
    def test_unknown_excludes_all_redmine_tools(self, mock_get_llm):
        mock_llm = self._make_mock_llm(mock_get_llm)
        from src.nodes.llm import llm_node
        llm_node(self._make_state("unknown"))
        # unknown은 redmine 툴이 없으므로 bind_tools가 호출되지 않거나
        # memory 툴만 포함되어야 함
        if mock_llm.bind_tools.called:
            names = self._bound_tool_names(mock_llm)
            self.assertNotIn("issues_list", names)
            self.assertNotIn("issues_create", names)
            self.assertNotIn("issues_update", names)
            self.assertNotIn("wiki_pages_list", names)

    @patch("src.nodes.llm.get_llm")
    def test_memory_tools_always_included(self, mock_get_llm):
        mock_llm = self._make_mock_llm(mock_get_llm)
        from src.nodes.llm import llm_node
        for intent in ("create_issue", "query_issue", "read_issue", "update_issue", "unknown"):
            mock_llm.reset_mock()
            llm_node(self._make_state(intent))
            if mock_llm.bind_tools.called:
                names = self._bound_tool_names(mock_llm)
                self.assertIn("search_nodes", names, f"intent={intent}: memory tool missing")

    @patch("src.nodes.llm.get_llm")
    def test_no_mcp_tools_in_state(self, mock_get_llm):
        mock_llm = self._make_mock_llm(mock_get_llm)
        from src.nodes.llm import llm_node
        state = {
            "messages": [HumanMessage(content="테스트")],
            "rag_context": "",
            "active_skills": [],
        }
        result = llm_node(state)
        # bind_tools 미호출, llm.invoke 직접 호출
        mock_llm.bind_tools.assert_not_called()
        self.assertIn("final_answer", result)


class TestSkillLoader(unittest.TestCase):
    """skill_loader_node의 온디맨드 검색 로직 검증"""

    def setUp(self):
        # 각 테스트 전 캐시 초기화
        import src.nodes.skill_loader as sl
        sl._skill_index = None

    def _make_state(self, intent: str, message: str = "테스트"):
        return {
            "messages": [HumanMessage(content=message)],
            "intent": intent,
        }

    def _write_skill(self, tmp_path, filename: str, data: dict):
        import yaml
        p = tmp_path / filename
        p.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

    def _run(self, tmp_path, intent: str, message: str = "테스트"):
        import src.nodes.skill_loader as sl
        sl._skill_index = None  # 각 호출마다 캐시 초기화
        with unittest.mock.patch.object(sl, "_build_index",
                                        wraps=lambda: sl._build_index.__wrapped__(str(tmp_path))):
            # _build_index의 skills_dir 인자를 tmp_path로 교체
            original = sl._build_index
            sl._build_index = lambda: original.__wrapped__(str(tmp_path)) if hasattr(original, '__wrapped__') else sl._build_index_real(str(tmp_path))
        # 직접 호출
        sl._skill_index = sl._build_index(str(tmp_path))
        return sl.skill_loader_node(self._make_state(intent, message))

    def _load(self, tmp_path, intent: str, message: str = "테스트"):
        import src.nodes.skill_loader as sl
        sl._skill_index = sl._build_index(str(tmp_path))
        return sl.skill_loader_node(self._make_state(intent, message))

    def test_intent_exact_match(self, tmp_path=None):
        """intent_tags 정확 매칭 — 해당 스킬만 반환"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "a.yaml").write_text(yaml.dump({
                "name": "SkillA", "description": "desc",
                "intent_tags": ["create_issue"], "rules": [], "priority": 1
            }, allow_unicode=True))
            (p / "b.yaml").write_text(yaml.dump({
                "name": "SkillB", "description": "desc",
                "intent_tags": ["query_issue"], "rules": [], "priority": 1
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("create_issue"))
            names = [s.split("\n")[0] for s in result["active_skills"]]
            self.assertTrue(any("SkillA" in n for n in names))
            self.assertFalse(any("SkillB" in n for n in names))

    def test_keyword_fallback(self):
        """intent 무매칭이지만 message 키워드가 일치하면 포함"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "a.yaml").write_text(yaml.dump({
                "name": "SkillA", "description": "desc",
                "intent_tags": ["create_issue"],
                "keywords": ["완료", "종료"],
                "rules": [], "priority": 1
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("query_issue", "이슈 조회하고 완료된 것 알려줘"))
            names = [s.split("\n")[0] for s in result["active_skills"]]
            self.assertTrue(any("SkillA" in n for n in names))

    def test_unknown_no_keyword_returns_empty(self):
        """unknown intent + 키워드 없음 → active_skills 빈 리스트"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "a.yaml").write_text(yaml.dump({
                "name": "SkillA", "description": "desc",
                "intent_tags": ["create_issue"], "keywords": ["생성"],
                "rules": [], "priority": 1
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("unknown", "안녕하세요"))
            self.assertEqual(result["active_skills"], [])

    def test_match_all_intents(self):
        """match_all_intents: true → 모든 intent에 포함"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "g.yaml").write_text(yaml.dump({
                "name": "GlobalSkill", "description": "desc",
                "match_all_intents": True, "rules": [], "priority": 1
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            for intent in ("create_issue", "query_issue", "unknown"):
                result = sl.skill_loader_node(self._make_state(intent))
                names = [s.split("\n")[0] for s in result["active_skills"]]
                self.assertTrue(any("GlobalSkill" in n for n in names), f"intent={intent}")

    def test_legacy_yaml_no_error(self):
        """메타데이터 없는 레거시 YAML — 오류 없이 처리"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "legacy.yaml").write_text(yaml.dump({
                "name": "LegacySkill", "description": "desc",
                "rules": [{"context": "ctx", "action": "act"}]
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("unknown", "안녕"))
            self.assertIsInstance(result["active_skills"], list)

    def test_dedup_stage1_and_stage2(self):
        """Stage 1 + Stage 2 모두 매칭 시 1회만 포함"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "a.yaml").write_text(yaml.dump({
                "name": "SkillA", "description": "desc",
                "intent_tags": ["update_issue"], "keywords": ["완료"],
                "rules": [], "priority": 1
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("update_issue", "완료 처리해줘"))
            self.assertEqual(len(result["active_skills"]), 1)

    def test_priority_sort(self):
        """priority 높은 스킬이 먼저 반환됨"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "a.yaml").write_text(yaml.dump({
                "name": "LowPriority", "description": "desc",
                "intent_tags": ["create_issue"], "rules": [], "priority": 1
            }, allow_unicode=True))
            (p / "b.yaml").write_text(yaml.dump({
                "name": "HighPriority", "description": "desc",
                "intent_tags": ["create_issue"], "rules": [], "priority": 5
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("create_issue"))
            self.assertIn("HighPriority", result["active_skills"][0])

    def test_missing_intent_key_graceful(self):
        """state에 intent 키 없어도 오류 없이 처리"""
        import src.nodes.skill_loader as sl
        sl._skill_index = {"by_intent": {}, "global": [], "all": []}
        result = sl.skill_loader_node({"messages": [HumanMessage(content="test")]})
        self.assertEqual(result["active_skills"], [])

    def test_format_uses_rules_not_actions(self):
        """포매터가 'rules' 키를 사용하는지 확인 (구 'actions' 버그 수정 검증)"""
        import tempfile, pathlib, src.nodes.skill_loader as sl, yaml
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "a.yaml").write_text(yaml.dump({
                "name": "RuleSkill", "description": "desc",
                "intent_tags": ["create_issue"],
                "rules": [{"context": "ctx", "action": "do something"}],
                "priority": 1
            }, allow_unicode=True))
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("create_issue"))
            self.assertIn("do something", result["active_skills"][0])
            self.assertNotIn("None", result["active_skills"][0])

    # ── SKILL.md (Claude Code 포맷) 호환성 테스트 ──────────────────────────

    def _write_skill_md(self, tmp_path, subdir: str, frontmatter: dict, body: str = "",
                        agents_policy: dict | None = None):
        """SKILL.md + agents/agent.yaml 구조 생성 헬퍼."""
        import yaml, pathlib
        skill_dir = pathlib.Path(tmp_path) / subdir
        skill_dir.mkdir(parents=True, exist_ok=True)
        fm = yaml.dump(frontmatter, allow_unicode=True)
        (skill_dir / "SKILL.md").write_text(f"---\n{fm}---\n\n{body}", encoding="utf-8")
        if agents_policy is not None:
            (skill_dir / "agents").mkdir(exist_ok=True)
            (skill_dir / "agents" / "agent.yaml").write_text(
                yaml.dump({"policy": agents_policy}, allow_unicode=True), encoding="utf-8"
            )

    def test_skill_md_loaded(self):
        """SKILL.md 파일 파싱 — name/description 반환"""
        import tempfile, src.nodes.skill_loader as sl
        with tempfile.TemporaryDirectory() as d:
            self._write_skill_md(d, "my-skill", {"name": "MySkill", "description": "test desc"}, "some body")
            sl._skill_index = sl._build_index(d)
            self.assertEqual(len(sl._skill_index["all"]), 1)
            self.assertEqual(sl._skill_index["all"][0]["name"], "MySkill")
            self.assertEqual(sl._skill_index["all"][0]["description"], "test desc")

    def test_skill_md_intent_match(self):
        """SKILL.md의 intent_tags 라우팅 작동"""
        import tempfile, src.nodes.skill_loader as sl
        with tempfile.TemporaryDirectory() as d:
            self._write_skill_md(d, "s", {
                "name": "MdSkill", "description": "d",
                "intent_tags": ["create_issue"], "priority": 1
            }, "body text")
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("create_issue"))
            self.assertTrue(any("MdSkill" in s for s in result["active_skills"]))
            result2 = sl.skill_loader_node(self._make_state("query_issue"))
            self.assertFalse(any("MdSkill" in s for s in result2["active_skills"]))

    def test_skill_md_body_in_output(self):
        """_format_skill 결과에 SKILL.md 본문이 포함됨"""
        import tempfile, src.nodes.skill_loader as sl
        with tempfile.TemporaryDirectory() as d:
            self._write_skill_md(d, "s", {
                "name": "BodySkill", "description": "d",
                "intent_tags": ["update_issue"], "priority": 1
            }, "## Rule\nDo the thing always.")
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("update_issue"))
            self.assertIn("Do the thing always.", result["active_skills"][0])

    def test_skill_md_agents_yaml_allow_implicit(self):
        """agents/agent.yaml allow_implicit_invocation: true → global 스킬"""
        import tempfile, src.nodes.skill_loader as sl
        with tempfile.TemporaryDirectory() as d:
            self._write_skill_md(d, "g", {
                "name": "GlobalMd", "description": "d"
            }, "global body", agents_policy={"allow_implicit_invocation": True})
            sl._skill_index = sl._build_index(d)
            self.assertEqual(len(sl._skill_index["global"]), 1)
            for intent in ("create_issue", "unknown"):
                result = sl.skill_loader_node(self._make_state(intent))
                self.assertTrue(any("GlobalMd" in s for s in result["active_skills"]))

    def test_skill_md_tags_as_keywords(self):
        """tags 필드 → keywords Stage 2 fallback으로 동작"""
        import tempfile, src.nodes.skill_loader as sl
        with tempfile.TemporaryDirectory() as d:
            self._write_skill_md(d, "t", {
                "name": "TagSkill", "description": "d",
                "tags": ["완료", "종료"]
            }, "tag body")
            sl._skill_index = sl._build_index(d)
            result = sl.skill_loader_node(self._make_state("unknown", "일감 완료 처리"))
            self.assertTrue(any("TagSkill" in s for s in result["active_skills"]))


if __name__ == "__main__":
    unittest.main()
