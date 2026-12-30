import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from backend.mcp.sonarqube import analyzer, client, scanner
from backend.mcp.sonarqube.config import SONARQUBE_CONFIG, SonarQubeConfig
from backend.mcp.sonarqube.scanner import ScannerRun
from backend.mcp.sonarqube.sonar_api import SonarQubeAPI


def make_config() -> SonarQubeConfig:
    return SonarQubeConfig(
        url="http://localhost:9000",
        bootstrap_token="bootstrap-test-token",
        scanner_command="sonar-scanner",
        docker_command="docker",
        mcp_image="sonarsource/sonarqube-mcp:latest",
        request_timeout_seconds=1,
        scanner_timeout_seconds=1,
        analysis_timeout_seconds=1,
        poll_interval_seconds=0.01,
    )


class ScannerTests(unittest.TestCase):
    def test_language_and_dynamic_coverage_properties(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "src").mkdir()
            (project / "tests").mkdir()
            (project / "src" / "app.py").write_text("print('ok')", encoding="utf-8")
            (project / "tests" / "test_app.py").write_text("", encoding="utf-8")
            (project / "coverage.xml").write_text("<coverage />", encoding="utf-8")

            self.assertEqual(scanner.detect_project_language(project), "Python")
            properties = scanner.build_scanner_properties(project, "demo", "Demo")

        self.assertEqual(properties["sonar.tests"], "tests")
        self.assertEqual(properties["sonar.python.coverage.reportPaths"], "coverage.xml")

    def test_scanner_uses_argument_list_and_token_environment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "main.py").write_text("", encoding="utf-8")

            def run(command, **kwargs):
                metadata_argument = next(
                    item for item in command if item.startswith("-Dsonar.scanner.metadataFilePath=")
                )
                metadata_path = Path(metadata_argument.split("=", 1)[1])
                metadata_path.write_text("ceTaskId=task-123\n", encoding="utf-8")
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with patch.object(scanner.subprocess, "run", side_effect=run) as run_mock:
                result = scanner.run_scanner(
                    project,
                    "demo",
                    "Demo",
                    "scanner-secret",
                    make_config(),
                )

        self.assertEqual(result, ScannerRun(task_id="task-123", language="Python"))
        command = run_mock.call_args.args[0]
        self.assertNotIn("scanner-secret", " ".join(command))
        self.assertEqual(run_mock.call_args.kwargs["env"]["SONAR_TOKEN"], "scanner-secret")
        self.assertNotIn("SONARQUBE_BOOTSTRAP_TOKEN", run_mock.call_args.kwargs["env"])
        self.assertNotIn("SONARQUBE_TOKEN", run_mock.call_args.kwargs["env"])
        self.assertFalse(run_mock.call_args.kwargs["shell"])

    def test_wait_for_analysis_returns_success_metadata(self) -> None:
        api = Mock()
        api.get_compute_engine_task.return_value = {
            "status": "SUCCESS",
            "analysisId": "analysis-123",
        }

        result = scanner.wait_for_analysis(api, "task-123", make_config())

        self.assertEqual(result, {"status": "SUCCESS", "analysis_id": "analysis-123"})


class SonarQubeAPITests(unittest.TestCase):
    def test_analysis_token_is_project_scoped_and_credentials_are_basic_auth(self) -> None:
        response = Mock()
        response.content = b'{"token":"temporary-token"}'
        response.json.return_value = {"token": "temporary-token"}
        session = Mock()
        session.request.return_value = response

        api = SonarQubeAPI(make_config(), session=session)
        token, token_name = api.create_analysis_token("demo")

        self.assertEqual(token, "temporary-token")
        self.assertTrue(token_name.startswith("se-assistant-"))
        self.assertEqual(session.auth, ("bootstrap-test-token", ""))
        self.assertEqual(
            session.request.call_args.kwargs["data"]["type"],
            "PROJECT_ANALYSIS_TOKEN",
        )


class MCPClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_pages_combines_all_issue_pages(self) -> None:
        class FakeSession:
            async def call_tool(self, _name, arguments):
                page = arguments["pageIndex"]
                data = {
                    "issues": [{"key": f"issue-{page}"}],
                    "paging": {"total": 2, "pageSize": 1},
                }
                return SimpleNamespace(isError=False, structuredContent=data)

        result = await client._fetch_pages(
            FakeSession(),
            "search_sonar_issues_in_projects",
            {"projectKeys": ["demo"]},
            ("issues",),
        )

        self.assertEqual([issue["key"] for issue in result["issues"]], ["issue-1", "issue-2"])

    async def test_fetch_pages_caps_result_count(self) -> None:
        class FakeSession:
            calls = 0

            async def call_tool(self, _name, arguments):
                self.calls += 1
                page = arguments["pageIndex"]
                data = {
                    "issues": [{"key": f"issue-{page}"}],
                    "paging": {"total": 5, "pageSize": 1},
                }
                return SimpleNamespace(isError=False, structuredContent=data)

        fake_session = FakeSession()
        with patch.object(client, "_MAX_ISSUE_RESULTS", 2):
            result = await client._fetch_pages(
                fake_session,
                "search_sonar_issues_in_projects",
                {"projectKeys": ["demo"]},
                ("issues",),
            )

        self.assertEqual(len(result["issues"]), 2)
        self.assertTrue(result["truncated"])
        self.assertEqual(fake_session.calls, 2)

    def test_issue_categories_include_legacy_types_and_impact_model(self) -> None:
        categorized = client._categorize_issues(
            [
                {"type": "BUG"},
                {"type": "VULNERABILITY"},
                {"impacts": [{"softwareQuality": "MAINTAINABILITY"}]},
            ]
        )

        self.assertEqual(len(categorized["bugs"]), 1)
        self.assertEqual(len(categorized["vulnerabilities"]), 1)
        self.assertEqual(len(categorized["code_smells"]), 1)


class AnalyzerTests(unittest.IsolatedAsyncioTestCase):
    async def test_workflow_returns_structured_data_and_revokes_token(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            api = Mock()
            api.ensure_project.return_value = True
            api.create_analysis_token.return_value = ("scanner-token", "temporary-name")
            api.revoke_token.return_value = None
            mcp_data = {
                "quality_gate": {"status": "OK"},
                "bugs": [],
                "vulnerabilities": [],
                "code_smells": [],
                "other_issues": [],
                "security_hotspots": [],
                "measures": {"component": {"measures": []}},
                "duplications": [],
            }
            with (
                patch.object(
                    analyzer,
                    "run_scanner",
                    return_value=ScannerRun("task-123", "Python"),
                ),
                patch.object(
                    analyzer,
                    "wait_for_analysis",
                    return_value={"status": "SUCCESS", "analysis_id": "analysis-123"},
                ),
                patch.object(analyzer, "get_analysis_data", new=AsyncMock(return_value=mcp_data)),
            ):
                result = await analyzer.analyze_project(
                    project,
                    "demo",
                    "Demo",
                    config=make_config(),
                    api=api,
                )

        api.revoke_token.assert_called_once_with("temporary-name")
        self.assertEqual(result["analysis"]["compute_engine_status"], "SUCCESS")
        self.assertEqual(result["analysis"]["quality_gate"]["status"], "OK")
        self.assertIn("measures", result)

    async def test_workflow_revokes_token_when_scanner_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            api = Mock()
            api.ensure_project.return_value = False
            api.create_analysis_token.return_value = ("scanner-token", "temporary-name")
            with patch.object(analyzer, "run_scanner", side_effect=RuntimeError("scanner failed")):
                with self.assertRaises(analyzer.SonarQubeAnalysisError):
                    await analyzer.analyze_project(
                        Path(directory),
                        "demo",
                        "Demo",
                        config=make_config(),
                        api=api,
                    )

        api.revoke_token.assert_called_once_with("temporary-name")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_live_sonarqube_mcp_read() -> None:
    """Verify tool discovery and one read call against an explicitly enabled service."""
    project_key = SONARQUBE_CONFIG.project_key
    if os.getenv("RUN_MCP_INTEGRATION") != "1":
        pytest.skip("Set RUN_MCP_INTEGRATION=1 to enable live MCP checks")
    if not SONARQUBE_CONFIG.read_token or not project_key:
        pytest.skip("Set SONARQUBE_TOKEN and SONARQUBE_PROJECT_KEY for live MCP checks")

    mcp_client = client.SonarQubeMCPClient(SONARQUBE_CONFIG)
    try:
        await mcp_client.connect()
        names = {tool["name"] for tool in await mcp_client.list_tools()}
        assert "get_project_quality_gate_status" in names
        result = await mcp_client.call_tool(
            "get_project_quality_gate_status",
            {"projectKey": project_key},
        )
        assert isinstance(result, dict)
    finally:
        await mcp_client.close()


if __name__ == "__main__":
    unittest.main()
