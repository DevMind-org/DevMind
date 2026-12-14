import os
import unittest
from types import SimpleNamespace

import pytest

from backend.mcp.github import analyzer, client
from backend.mcp.github.config import GITHUB_CONFIG, GitHubConfig


def make_config() -> GitHubConfig:
    return GitHubConfig(
        token="test-token",
        docker_command="docker",
        mcp_image="ghcr.io/github/github-mcp-server",
        toolsets=("context", "repos", "issues", "pull_requests"),
        timeout_seconds=1,
        max_items=5,
        max_file_chars=20,
    )


class ClientAdapterTests(unittest.TestCase):
    def test_decodes_structured_and_json_text_results(self) -> None:
        structured = SimpleNamespace(
            isError=False,
            structuredContent={"ok": True},
            content=[],
        )
        text = SimpleNamespace(
            isError=False,
            structuredContent=None,
            content=[SimpleNamespace(text='{"items": [1]}')],
        )

        self.assertEqual(client._decode_result(structured), {"ok": True})
        self.assertEqual(client._decode_result(text), {"items": [1]})

    def test_tool_error_redacts_token(self) -> None:
        result = SimpleNamespace(
            isError=True,
            content=[SimpleNamespace(text="invalid test-token")],
        )

        with self.assertRaises(client.GitHubMCPError) as caught:
            client._decode_result(result, "test-token")

        self.assertNotIn("test-token", str(caught.exception))


class AnalyzerTests(unittest.IsolatedAsyncioTestCase):
    async def test_repository_analysis_uses_discovered_tools_and_shapes_result(self) -> None:
        tool_schemas = {
            "get_repository": ["owner", "repo"],
            "get_repository_tree": ["owner", "repo", "path"],
            "get_file_contents": ["owner", "repo", "path"],
            "list_branches": ["owner", "repo"],
            "list_commits": ["owner", "repo"],
            "list_issues": ["owner", "repo"],
            "list_pull_requests": ["owner", "repo"],
            "pull_request_read": ["owner", "repo", "pullNumber", "method"],
            "list_workflows": ["owner", "repo"],
            "list_workflow_runs": ["owner", "repo"],
            "list_code_scanning_alerts": ["owner", "repo"],
            "list_dependabot_alerts": ["owner", "repo"],
        }
        tools = [
            {
                "name": name,
                "description": "",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        field: (
                            {"type": "string", "enum": ["get_diff", "list"]}
                            if field == "method"
                            else {"type": "string"}
                        )
                        for field in properties
                    },
                    "required": properties,
                },
            }
            for name, properties in tool_schemas.items()
        ]

        class FakeClient:
            async def list_tools(self):
                return tools

            async def call_tool(self, name, arguments):
                if name == "get_repository":
                    return {
                        "repository": {
                            "full_name": "octo/project",
                            "default_branch": "main",
                            "description": "Example repository",
                        }
                    }
                if name == "get_repository_tree":
                    return {
                        "tree": [
                            {"path": "README.md", "type": "blob"},
                            {"path": "pyproject.toml", "type": "blob"},
                            {"path": ".github/workflows/ci.yml", "type": "blob"},
                            {"path": "src/app.py", "type": "blob"},
                        ]
                    }
                if name == "list_pull_requests":
                    return {"items": [{"number": 7}]}
                if name == "pull_request_read":
                    return {"diff": "diff --git a/src/app.py"}
                if name == "get_file_contents":
                    return "project configuration"
                return {"items": []}

        result = await analyzer.analyze_repository(
            "octo",
            "project",
            config=make_config(),
            client=FakeClient(),
        )

        self.assertEqual(result["repository"]["default_branch"], "main")
        self.assertIn("README.md", result["structure"]["files"])
        self.assertIn("pyproject.toml", result["important_files"]["files"])
        self.assertIn("src/app.py", result["important_files"]["files"])
        self.assertEqual(result["pull_requests"]["diffs"]["diffs"][0]["number"], 7)
        self.assertTrue(result["actions"]["workflows"]["available"])
        self.assertIn("dependabot", result["security"])

    async def test_unavailable_optional_tools_are_explicit(self) -> None:
        tools = [
            {
                "name": "get_repository",
                "description": "",
                "input_schema": {
                    "properties": {"owner": {}, "repo": {}},
                    "required": ["owner", "repo"],
                },
            },
            {
                "name": "get_repository_tree",
                "description": "",
                "input_schema": {
                    "properties": {"owner": {}, "repo": {}, "path": {}},
                    "required": ["owner", "repo", "path"],
                },
            },
        ]

        class FakeClient:
            async def list_tools(self):
                return tools

            async def call_tool(self, name, arguments):
                if name == "get_repository":
                    return {"full_name": "octo/project", "default_branch": "main"}
                return {"tree": []}

        result = await analyzer.analyze_repository(
            "octo",
            "project",
            config=make_config(),
            client=FakeClient(),
        )

        self.assertFalse(result["actions"]["workflows"]["available"])
        self.assertIn("reason", result["security"]["dependabot"])


@pytest.mark.integration
@pytest.mark.asyncio
async def test_live_github_mcp_repository_read() -> None:
    """Verify repository ingestion when live credentials and a target are configured."""
    if os.getenv("RUN_MCP_INTEGRATION") != "1":
        pytest.skip("Set RUN_MCP_INTEGRATION=1 to enable live MCP checks")
    if not GITHUB_CONFIG.token or not GITHUB_CONFIG.owner or not GITHUB_CONFIG.repo:
        pytest.skip("Set GITHUB_TOKEN, GITHUB_OWNER, and GITHUB_REPO for live MCP checks")

    result = await analyzer.analyze_repository(
        GITHUB_CONFIG.owner,
        GITHUB_CONFIG.repo,
        config=GITHUB_CONFIG,
    )

    assert result["structure"]["available"]
    assert result["repository"]["full_name"]


if __name__ == "__main__":
    unittest.main()
