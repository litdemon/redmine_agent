"""
통합 테스트: Gemini + Scheduler + Webhook 전체 플로우 검증
실제 외부 서비스(LLM, Redmine) 호출 없이 모킹으로 end-to-end 경로를 확인합니다.
"""
import unittest
from unittest.mock import patch, MagicMock, AsyncMock
from langchain_core.messages import HumanMessage


class TestWebhookFlow(unittest.TestCase):
    """Webhook → jobs → Agent 흐름 검증"""

    @patch("src.jobs.run_agent_task")
    def test_on_webhook_issue_created(self, mock_run):
        from src.jobs import on_webhook_issue_created
        on_webhook_issue_created("42", "서버 오류 발생")
        mock_run.assert_called_once()
        prompt = mock_run.call_args[0][0]
        self.assertIn("42", prompt)
        self.assertIn("서버 오류 발생", prompt)

    @patch("src.jobs.run_agent_task")
    def test_on_webhook_issue_updated_with_changes(self, mock_run):
        from src.jobs import on_webhook_issue_updated
        journal = {"details": [{"property": "attr", "name": "status_id", "old_value": "1", "new_value": "2"}]}
        on_webhook_issue_updated("42", "서버 오류", journal)
        mock_run.assert_called_once()
        prompt = mock_run.call_args[0][0]
        self.assertIn("42", prompt)
        self.assertIn("status_id", prompt)

    @patch("src.jobs.run_agent_task")
    def test_on_webhook_issue_closed(self, mock_run):
        from src.jobs import on_webhook_issue_closed
        on_webhook_issue_closed("42", "서버 오류")
        mock_run.assert_called_once()
        prompt = mock_run.call_args[0][0]
        self.assertIn("완료", prompt)


class TestSchedulerFlow(unittest.TestCase):
    """Scheduler → jobs → Agent 흐름 검증"""

    @patch("src.jobs.run_agent_task")
    @patch.dict("os.environ", {"REPORT_PROJECT_IDS": "2,3"})
    def test_daily_report_job_multiple_projects(self, mock_run):
        from src.jobs import daily_report_job
        daily_report_job()
        self.assertEqual(mock_run.call_count, 2)
        prompts = [call[0][0] for call in mock_run.call_args_list]
        self.assertTrue(any("2" in p for p in prompts))
        self.assertTrue(any("3" in p for p in prompts))

    @patch("src.jobs.run_agent_task")
    @patch.dict("os.environ", {"REPORT_PROJECT_IDS": "2"})
    def test_daily_report_job_single_project(self, mock_run):
        from src.jobs import daily_report_job
        daily_report_job()
        mock_run.assert_called_once()


class TestAgentEndToEnd(unittest.TestCase):
    """run_agent_task → agent.invoke 전체 경로 검증"""

    @patch("src.nodes.llm.get_llm")
    def test_run_agent_task_returns_answer(self, mock_get_llm):
        from langchain_core.messages import AIMessage

        mock_llm = MagicMock()
        mock_llm.bind_tools.return_value.ainvoke = AsyncMock(
            return_value=AIMessage(content="현재 진행 중인 이슈는 3개입니다.")
        )
        mock_get_llm.return_value = mock_llm

        from src.jobs import run_agent_task
        result = run_agent_task("프로젝트 현황 요약해줘")
        self.assertEqual(result.get("final_answer"), "현재 진행 중인 이슈는 3개입니다.")

    @patch("src.nodes.llm.get_llm")
    def test_run_agent_task_with_tool_calls(self, mock_get_llm):
        from langchain_core.messages import AIMessage

        mock_llm = MagicMock()
        first_response = AIMessage(
            content="",
            tool_calls=[{"name": "issues_list", "args": {"project_id": "2"}, "id": "call_1", "type": "tool_call"}]
        )
        second_response = AIMessage(content="이슈 목록을 조회했습니다.")
        mock_llm.bind_tools.return_value.ainvoke = AsyncMock(
            side_effect=[first_response, second_response]
        )
        mock_get_llm.return_value = mock_llm

        from src.jobs import run_agent_task
        result = run_agent_task("이슈 목록 조회해줘")
        self.assertEqual(result.get("final_answer"), "이슈 목록을 조회했습니다.")


class TestAutoQaTransition(unittest.TestCase):
    """auto_qa_transition: done_ratio=100 감지 및 QA 전환 검증"""

    def test_is_done_ratio_completed_true(self):
        from src.jobs import _is_done_ratio_completed
        details = [{"property": "attr", "name": "done_ratio", "old_value": "50", "new_value": "100"}]
        self.assertTrue(_is_done_ratio_completed(details))

    def test_is_done_ratio_completed_false(self):
        from src.jobs import _is_done_ratio_completed
        details = [{"property": "attr", "name": "done_ratio", "old_value": "0", "new_value": "50"}]
        self.assertFalse(_is_done_ratio_completed(details))

    @patch("src.jobs.requests.put")
    @patch.dict("os.environ", {"REDMINE_URL": "http://redmine.test", "REDMINE_API_KEY": "testkey"})
    def test_auto_qa_transition_calls_redmine_api(self, mock_put):
        from src.jobs import auto_qa_transition
        mock_put.return_value = MagicMock(status_code=200)
        mock_put.return_value.raise_for_status = MagicMock()
        auto_qa_transition("42")
        mock_put.assert_called_once()
        call_kwargs = mock_put.call_args
        payload = call_kwargs[1]["json"]["issue"]
        self.assertEqual(payload["category_id"], 11)
        self.assertEqual(payload["assigned_to_id"], 10)
        self.assertEqual(payload["status_id"], 4)

    @patch("src.jobs.auto_qa_transition")
    def test_webhook_updated_triggers_qa_on_done_ratio_100(self, mock_qa):
        from src.jobs import on_webhook_issue_updated
        journal = {"details": [
            {"property": "attr", "name": "done_ratio", "old_value": "80", "new_value": "100"}
        ]}
        on_webhook_issue_updated("42", "테스트 이슈", journal)
        mock_qa.assert_called_once_with("42")

    @patch("src.jobs.run_agent_task")
    def test_webhook_updated_skips_qa_on_partial_progress(self, mock_run):
        from src.jobs import on_webhook_issue_updated
        journal = {"details": [
            {"property": "attr", "name": "done_ratio", "old_value": "0", "new_value": "50"}
        ]}
        on_webhook_issue_updated("42", "테스트 이슈", journal)
        mock_run.assert_called_once()  # 일반 에이전트 처리로 전달


class TestConfigStatusEndpoint(unittest.TestCase):
    """/api/config-status 엔드포인트 검증"""

    def _get_client(self):
        from fastapi.testclient import TestClient
        from src.server import app
        return TestClient(app, raise_server_exceptions=False)

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "google", "LLM_MODEL": "gemini-2.0-flash",
        "GEMINI_API_KEY": "test_key",
        "REDMINE_URL": "http://localhost:3000", "REDMINE_API_KEY": "test_redmine_key",
    })
    def test_config_status_ok(self):
        client = self._get_client()
        resp = client.get("/api/config-status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["missing"], {})
        self.assertEqual(data["provider"], "google")

    @patch("src.setup_handler.check_missing_vars",
           return_value={"REDMINE_API_KEY": "Redmine API 키"})
    def test_config_status_missing_redmine_key(self, _mock):
        client = self._get_client()
        resp = client.get("/api/config-status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["ok"])
        self.assertIn("REDMINE_API_KEY", data["missing"])


if __name__ == "__main__":
    unittest.main()
