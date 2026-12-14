"""Policy enforcement for tool and model access."""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - exercised when PyYAML is absent.
    yaml = None


_DEFAULT_POLICIES: dict[str, Any] = {
    "agents": {
        "default": {
            "tools": ["load_fixture_files"],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [],
        },
        "code_analysis": {
            "tools": ["load_fixture_files"],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [],
        },
        "test_generation": {
            "tools": ["sandbox.run_tests"],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [],
        },
        "review": {
            "tools": ["load_fixture_files"],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [],
        },
        "debug": {
            "tools": ["load_fixture_files", "sandbox.run_tests"],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [],
        },
        "devops": {
            "tools": [
                "load_fixture_files",
                "github.push",
                "github.push_files",
                "github.add_issue_comment",
                "github.add_reply_to_pull_request_comment",
                "github.merge",
                "github.create_pull_request",
            ],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [
                "github.push",
                "github.push_files",
                "github.add_issue_comment",
                "github.add_reply_to_pull_request_comment",
                "github.merge",
                "github.create_pull_request",
            ],
        },
        "documentation": {
            "tools": ["load_fixture_files"],
            "llm_models": ["qwen2.5-coder:7b", "phi4-mini:latest"],
            "requires_approval": [],
        },
    }
}


class PolicyEngine:
    """Allow-list policy engine with a deny-by-default stance."""

    def __init__(self, policy_path: str | Path | None = None) -> None:
        self.policy_path = (
            Path(policy_path)
            if policy_path
            else Path(__file__).resolve().with_name("policies.yaml")
        )
        self._policies = self._load_policies()

    def _load_policies(self) -> dict[str, Any]:
        """Load YAML policies; fall back to a minimal safe allow-list."""
        if self.policy_path.exists() and yaml is not None:
            try:
                with self.policy_path.open("r", encoding="utf-8") as handle:
                    loaded = yaml.safe_load(handle) or {}
                if isinstance(loaded, dict):
                    return self._merge_policies(_DEFAULT_POLICIES, loaded)
            except (OSError, ValueError, TypeError):
                pass
        return _DEFAULT_POLICIES["agents"]

    @staticmethod
    def _merge_policies(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        """Merge nested policy dicts without dropping the default allow-list."""
        merged = {
            agent_name: {
                key: list(value)
                if isinstance(value, list)
                else ({**value} if isinstance(value, dict) else value)
                for key, value in values.items()
            }
            for agent_name, values in base.get("agents", {}).items()
        }
        for agent_name, values in (override.get("agents", {}) or {}).items():
            current = merged.setdefault(agent_name, {})
            if isinstance(values, dict):
                for key, value in values.items():
                    if isinstance(value, list):
                        current[key] = list(dict.fromkeys([*current.get(key, []), *value]))
                    elif isinstance(value, dict):
                        current[key] = {**current.get(key, {}), **value}
                    else:
                        current[key] = value
        return merged

    def allow_tool(self, agent: str | None, tool_name: str) -> bool:
        """Return true when the action is explicitly allow-listed."""
        agent_name = agent or "default"
        agent_policy = self._policies.get(agent_name, self._policies.get("default", {}))
        tools = set(agent_policy.get("tools", []))
        return tool_name in tools

    def require_approval(self, agent: str | None, tool_name: str) -> bool:
        """True when the tool should pause for human approval."""
        agent_name = agent or "default"
        agent_policy = self._policies.get(agent_name, self._policies.get("default", {}))
        approved = set(agent_policy.get("requires_approval", []))
        return tool_name in approved

    def allow_model(self, agent: str | None, model: str | None) -> bool:
        """Only permit configured models, or all models when no policy exists."""
        if model is None:
            return True
        agent_name = agent or "default"
        agent_policy = self._policies.get(agent_name, self._policies.get("default", {}))
        allowed_models = agent_policy.get("llm_models")
        if not allowed_models:
            return True
        return model in set(allowed_models)

    def ensure_allowed_tool(self, agent: str | None, tool_name: str) -> None:
        """Raise a permission error when the tool is denied by policy."""
        if not self.allow_tool(agent, tool_name):
            raise PermissionError(
                f"Tool is not allow-listed for agent '{agent or 'default'}': {tool_name}"
            )

    def ensure_allowed_model(self, agent: str | None, model: str | None) -> None:
        """Raise a permission error when the model choice is blocked."""
        if not self.allow_model(agent, model):
            raise PermissionError(
                f"Model is not allow-listed for agent '{agent or 'default'}': {model}"
            )
