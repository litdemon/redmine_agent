"""
QA acceptance tests for Redmine issues #91, #92, and #99-#102.

These tests lock the requested behavior without calling external Redmine,
LLM, or scheduler services.
"""
import importlib
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from langchain_core.messages import HumanMessage


ROOT = Path(__file__).resolve().parents[1]


class TestIssue91DomainSeparation(unittest.TestCase):
    def test_agent_graph_has_no_redmine_specific_routing_names(self):
        source = (ROOT / "src" / "agent.py").read_text(encoding="utf-8").lower()

        self.assertNotIn("redmine", source)
        self.assertNotIn("check_unassigned", source)
        self.assertNotIn("alert", source)

    def test_router_defaults_are_generic(self):
        import src.nodes.router as router

        router = importlib.reload(router)

        self.assertNotIn("check_unassigned", router.INTENT_DESCRIPTIONS)
        self.assertEqual(router._classify_with_keywords("미할당 일감"), "unknown")

    def test_redmine_domain_registers_unassigned_intent_explicitly(self):
        import src.nodes.router as router

        router = importlib.reload(router)
        from src.domains.redmine import RedmineDomainAdapter

        domain = RedmineDomainAdapter()
        router.register_intents(domain.intent_descriptions())
        router.register_keyword_rules(domain.keyword_rules())

        self.assertIn("check_unassigned", router.INTENT_DESCRIPTIONS)
        self.assertEqual(router._classify_with_keywords("미할당 일감 확인"), "check_unassigned")


class TestIssue92ImportSideEffects(unittest.TestCase):
    def test_alert_import_does_not_authenticate_redmine(self):
        sys.modules.pop("src.nodes.alert", None)

        with patch.dict("os.environ", {"REDMINE_API_KEY": ""}, clear=False):
            with patch("redminelib.Redmine") as redmine_cls:
                import src.nodes.alert as alert

                self.assertIsNone(alert._alert_manager)
                redmine_cls.assert_not_called()

    def test_alert_manager_is_lazy_factory(self):
        sys.modules.pop("src.nodes.alert", None)

        with patch.dict("os.environ", {"REDMINE_URL": "https://redmine.example", "REDMINE_API_KEY": "secret"}, clear=False):
            with patch("redminelib.Redmine") as redmine_cls:
                redmine = MagicMock()
                redmine_cls.return_value = redmine

                import src.nodes.alert as alert

                redmine_cls.assert_not_called()
                manager = alert.get_alert_manager()

                self.assertIsNotNone(manager)
                redmine_cls.assert_called_once_with("https://redmine.example", key="secret")
                redmine.auth.assert_called_once()

    def test_scheduler_import_does_not_start_scheduler(self):
        sys.modules.pop("src.scheduler", None)

        with patch("apscheduler.schedulers.background.BackgroundScheduler") as scheduler_cls:
            import src.scheduler as scheduler

            self.assertFalse(scheduler.scheduler_manager._initialized)
            scheduler_cls.assert_not_called()


class TestIssue99CredentialManager(unittest.TestCase):
    def test_mcp_env_placeholders_are_resolved_from_process_env(self):
        from src.credential_manager import CredentialManager

        manager = CredentialManager()
        server_config = {
            "env": {
                "REDMINE_URL": "${REDMINE_URL}",
                "REDMINE_API_KEY": "${REDMINE_API_KEY}",
                "STATIC_VALUE": "unchanged",
            }
        }

        with patch.dict(
            "os.environ",
            {"REDMINE_URL": "https://redmine.example", "REDMINE_API_KEY": "secret-key"},
            clear=False,
        ):
            env = manager.build_server_env(server_config)

        self.assertEqual(env["REDMINE_URL"], "https://redmine.example")
        self.assertEqual(env["REDMINE_API_KEY"], "secret-key")
        self.assertEqual(env["STATIC_VALUE"], "unchanged")

    def test_agent_state_has_no_credential_fields(self):
        source = (ROOT / "src" / "state.py").read_text(encoding="utf-8").lower()

        self.assertNotIn("api_key", source)
        self.assertNotIn("password", source)
        self.assertNotIn("credential", source)


class TestIssue100RagImplementation(unittest.TestCase):
    def test_rag_routes_by_domain_and_includes_source_score_metadata(self):
        import src.nodes.rag as rag

        class FakeVector:
            def tolist(self):
                return [0.1, 0.2, 0.3]

        class FakeModel:
            def embed(self, texts):
                self.texts = texts
                return [FakeVector()]

        collections_response = MagicMock()
        collections_response.json.return_value = {
            "result": {
                "collections": [{"name": "redmine_docs"}, {"name": "jira_docs"}],
            }
        }
        collections_response.raise_for_status.return_value = None

        info_response = MagicMock()
        info_response.json.return_value = {
            "result": {"config": {"params": {"vectors": {"size": rag._EMBED_DIM}}}}
        }
        info_response.raise_for_status.return_value = None

        search_response = MagicMock()
        search_response.json.return_value = {
            "result": [
                {
                    "score": 0.9876,
                    "payload": {
                        "source": "jira-kb.md",
                        "text": "Jira routing guide",
                        "metadata": {"domain": "jira", "doc_id": "J-1"},
                    },
                }
            ]
        }
        search_response.raise_for_status.return_value = None

        session = MagicMock()
        session.get.side_effect = [collections_response, info_response]
        session.post.return_value = search_response

        state = {"messages": [HumanMessage(content="jira workflow")], "intent": "jira_query"}
        with patch.object(rag, "_qdrant_session", return_value=session), \
             patch.object(rag, "_get_embed_model", return_value=FakeModel()), \
             patch.dict("os.environ", {"QDRANT_URL": "http://qdrant.local"}, clear=False):
            result = rag.rag_node(state)

        session.post.assert_called_once()
        self.assertIn("/collections/jira_docs/points/search", session.post.call_args.args[0])
        self.assertIn("source=jira-kb.md", result["rag_context"])
        self.assertIn("score=0.988", result["rag_context"])
        self.assertIn("metadata={'domain': 'jira', 'doc_id': 'J-1'}", result["rag_context"])
        self.assertIn("Jira routing guide", result["rag_context"])

    def test_rag_degrades_to_empty_context_when_qdrant_unavailable(self):
        import src.nodes.rag as rag

        session = MagicMock()
        session.get.side_effect = RuntimeError("qdrant down")

        with patch.object(rag, "_qdrant_session", return_value=session):
            result = rag.rag_node({"messages": [HumanMessage(content="redmine")], "intent": "redmine_query"})

        self.assertEqual(result, {"rag_context": ""})


class TestIssue101Observability(unittest.IsolatedAsyncioTestCase):
    async def test_instrumented_node_logs_input_output_and_duration(self):
        from src.agent import _instrument_node

        async def node(state):
            return {"final_answer": "done"}

        with patch("src.agent.log_node_input") as log_input, \
             patch("src.agent.log_node_output") as log_output, \
             patch("src.agent.trace_node") as trace_node:
            trace_node.return_value.__aenter__.return_value = None
            trace_node.return_value.__aexit__.return_value = None

            result = await _instrument_node("sample", node)({"messages": [HumanMessage(content="hi")]})

        self.assertEqual(result, {"final_answer": "done"})
        log_input.assert_called_once()
        log_output.assert_called_once_with("sample", {"final_answer": "done"})
        trace_node.assert_called_once_with("sample")

    def test_trace_state_summary_redacts_sensitive_fields(self):
        from src.tracer import summarize_state

        summary = summarize_state({"api_key": "secret", "messages": [HumanMessage(content="hello")]})

        self.assertEqual(summary["api_key"], "[redacted]")
        self.assertEqual(summary["messages"], {"type": "list", "count": 1})


class TestIssue102HumanInTheLoopPolicy(unittest.IsolatedAsyncioTestCase):
    async def test_destructive_tool_is_blocked_until_explicit_confirmation(self):
        from src.nodes.approval_gate import approval_gate_node

        blocked = await approval_gate_node({
            "messages": [HumanMessage(content="일감 삭제해줘")],
            "tool_calls": [{"name": "redmine__issues_delete", "args": {"id": 1}, "id": "call-1"}],
        })
        allowed = await approval_gate_node({
            "messages": [HumanMessage(content="confirm 일감 삭제해줘")],
            "tool_calls": [{"name": "redmine__issues_delete", "args": {"id": 1}, "id": "call-1"}],
        })

        self.assertEqual(blocked["tool_calls"], [])
        self.assertIn("파괴적 작업 차단", blocked["final_answer"])
        self.assertEqual(allowed, {})


if __name__ == "__main__":
    unittest.main()
