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
        }
        result = llm_node(state)

        self.assertEqual(len(result["tool_calls"]), 1)
        self.assertEqual(result["tool_calls"][0]["name"], "issues_list")


if __name__ == "__main__":
    unittest.main()
