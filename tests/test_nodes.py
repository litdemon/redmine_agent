"""
유닛 테스트: skill_selector_node, tool_selector_node

실제 LLM 호출 없이 mock을 사용해 노드 로직을 검증합니다.
"""
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from langchain_core.messages import HumanMessage, AIMessage


SAMPLE_TOOLS = [
    {"server": "redmine-mcp", "name": "issues_list", "description": "List issues", "input_schema": {}},
    {"server": "redmine-mcp", "name": "issues_create", "description": "Create issue", "input_schema": {}},
    {"server": "redmine-mcp", "name": "projects_list", "description": "List projects", "input_schema": {}},
    {"server": "memory", "name": "add_observations", "description": "Store memory", "input_schema": {}},
]

SAMPLE_SKILL = {
    "name": "Daily Reporting",
    "description": "일일 보고",
    "keywords": [],
    "priority": 0,
    "trigger_conditions": {"intents": [], "keywords": [], "match_all": False},
    "policy": {"forbidden_tools": [], "required_comment": False, "constraints": []},
    "rules": [],
    "body": "",
    "intent_tags": [],
    "match_all_intents": False,
    "tags": [],
}


class TestSkillSelectorNode(unittest.IsolatedAsyncioTestCase):
    """skill_selector_node: LLM 성공 / 실패 시 폴백 경로 모두 검증"""

    def _make_state(self, text: str) -> dict:
        return {"messages": [HumanMessage(content=text)]}

    @patch("src.nodes.skill_selector.get_cheap_llm")
    @patch("src.nodes.skill_selector._build_index")
    async def test_llm_path_sets_intent_and_skills(self, mock_build_index, mock_get_llm):
        mock_build_index.return_value = {
            "all": [SAMPLE_SKILL],
            "by_intent": {},
            "global": [],
        }
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(
            content='{"intent": "query_issue", "skill_names": ["Daily Reporting"]}'
        ))
        mock_get_llm.return_value = mock_llm

        import src.nodes.skill_selector as mod
        mod._skill_index = None  # 캐시 초기화

        from src.nodes.skill_selector import skill_selector_node
        result = await skill_selector_node(self._make_state("프로젝트 현황 알려줘"))

        self.assertEqual(result["intent"], "query_issue")
        self.assertEqual(len(result["active_skills"]), 1)
        self.assertIn("forbidden_tools", result)

    @patch("src.nodes.skill_selector.get_cheap_llm")
    @patch("src.nodes.skill_selector._build_index")
    async def test_fallback_on_llm_error(self, mock_build_index, mock_get_llm):
        mock_build_index.return_value = {
            "all": [],
            "by_intent": {},
            "global": [],
        }
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(side_effect=RuntimeError("API error"))
        mock_get_llm.return_value = mock_llm

        import src.nodes.skill_selector as mod
        mod._skill_index = None

        from src.nodes.skill_selector import skill_selector_node
        result = await skill_selector_node(self._make_state("이슈 조회해줘"))

        # 폴백 경로: intent는 반드시 유효한 값
        self.assertIn(result["intent"], {
            "check_unassigned", "create_issue", "query_issue",
            "read_issue", "update_issue", "unknown",
        })

    @patch("src.nodes.skill_selector.get_cheap_llm")
    @patch("src.nodes.skill_selector._build_index")
    async def test_invalid_intent_becomes_unknown(self, mock_build_index, mock_get_llm):
        mock_build_index.return_value = {"all": [], "by_intent": {}, "global": []}
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(
            content='{"intent": "not_a_real_intent", "skill_names": []}'
        ))
        mock_get_llm.return_value = mock_llm

        import src.nodes.skill_selector as mod
        mod._skill_index = None

        from src.nodes.skill_selector import skill_selector_node
        result = await skill_selector_node(self._make_state("hello"))
        self.assertEqual(result["intent"], "unknown")


class TestToolSelectorNode(unittest.IsolatedAsyncioTestCase):
    """tool_selector_node: LLM 성공 / 실패 시 폴백, memory 도구 항상 포함"""

    def _make_state(self, text: str, intent: str = "query_issue") -> dict:
        return {
            "messages": [HumanMessage(content=text)],
            "intent": intent,
            "active_skills": [],
            "mcp_tools": SAMPLE_TOOLS,
        }

    @patch("src.nodes.tool_selector.get_cheap_llm")
    async def test_llm_path_selects_tools(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(
            content='{"tools": ["issues_list"]}'
        ))
        mock_get_llm.return_value = mock_llm

        from src.nodes.tool_selector import tool_selector_node
        result = await tool_selector_node(self._make_state("이슈 목록 보여줘"))

        # memory 도구는 항상 포함
        self.assertIn("add_observations", result["selected_tool_names"])
        self.assertIn("issues_list", result["selected_tool_names"])

    @patch("src.nodes.tool_selector.get_cheap_llm")
    async def test_fallback_on_llm_error(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(side_effect=RuntimeError("timeout"))
        mock_get_llm.return_value = mock_llm

        from src.nodes.tool_selector import tool_selector_node
        result = await tool_selector_node(self._make_state("이슈 목록 보여줘", intent="query_issue"))

        # 폴백: query_issue 그룹의 도구 + memory
        self.assertIn("issues_list", result["selected_tool_names"])
        self.assertIn("add_observations", result["selected_tool_names"])

    @patch("src.nodes.tool_selector.get_cheap_llm")
    async def test_memory_tools_always_included(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(return_value=AIMessage(content='{"tools": []}'))
        mock_get_llm.return_value = mock_llm

        from src.nodes.tool_selector import tool_selector_node
        result = await tool_selector_node(self._make_state("아무거나"))
        self.assertIn("add_observations", result["selected_tool_names"])

    async def test_empty_mcp_tools_returns_empty(self):
        state = {
            "messages": [HumanMessage(content="test")],
            "intent": "query_issue",
            "active_skills": [],
            "mcp_tools": [],
        }
        from src.nodes.tool_selector import tool_selector_node
        result = await tool_selector_node(state)
        self.assertEqual(result["selected_tool_names"], [])


class TestApprovalGateNode(unittest.IsolatedAsyncioTestCase):
    """approval_gate_node: 파괴적 도구 차단 / 확인 키워드 통과 검증"""

    def _make_state(self, tool_names: list[str], message: str = "삭제해줘") -> dict:
        from langchain_core.messages import HumanMessage
        return {
            "messages": [HumanMessage(content=message)],
            "tool_calls": [{"name": n, "args": {}, "id": f"id_{i}"} for i, n in enumerate(tool_names)],
        }

    async def test_non_destructive_passes(self):
        from src.nodes.approval_gate import approval_gate_node
        state = self._make_state(["redmine__issues_update", "redmine__issues_get"])
        result = await approval_gate_node(state)
        self.assertEqual(result, {})

    async def test_destructive_blocked_without_confirm(self):
        from src.nodes.approval_gate import approval_gate_node
        state = self._make_state(["redmine__issues_delete"])
        result = await approval_gate_node(state)
        self.assertEqual(result["tool_calls"], [])
        self.assertIn("차단", result["final_answer"])

    async def test_destructive_allowed_with_confirm(self):
        from src.nodes.approval_gate import approval_gate_node
        state = self._make_state(["redmine__issues_delete"], message="confirm 이슈 삭제해줘")
        result = await approval_gate_node(state)
        self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
