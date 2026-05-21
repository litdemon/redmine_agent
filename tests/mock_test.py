import asyncio
import unittest
from unittest.mock import MagicMock, AsyncMock, patch
from langchain_core.messages import HumanMessage, AIMessage
from src.state import AgentState
from src.nodes.router import router_node
from src.nodes.llm import llm_node
from src.agent import create_agent

class TestAgentLogic(unittest.TestCase):
    def test_router_classification(self):
        state = {"messages": [HumanMessage(content="일감 하나 만들어줘")]}
        result = router_node(state)
        self.assertEqual(result["intent"], "create_issue")

    @patch("src.nodes.llm.get_llm")
    def test_llm_node_response(self, mock_get_llm):
        from langchain_core.messages import AIMessage
        mock_llm = MagicMock()
        mock_response = AIMessage(content="I will create an issue for you.")
        mock_llm.bind_tools.return_value.ainvoke = AsyncMock(return_value=mock_response)
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        mock_get_llm.return_value = mock_llm

        state = {
            "messages": [HumanMessage(content="create issue")],
            "rag_context": "",
            "active_skills": [],
            "intent": "create_issue",
            "mcp_tools": []
        }
        result = asyncio.run(llm_node(state))
        self.assertEqual(result["final_answer"], "I will create an issue for you.")

if __name__ == "__main__":
    unittest.main()
