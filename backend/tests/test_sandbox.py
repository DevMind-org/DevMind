"""Tests for Docker sandbox execution."""

from typing import Any

import pytest

from backend.security.sandbox import run_in_sandbox


class FakeContainer:
    """Small Docker container double."""

    def __init__(self, timeout: bool = False) -> None:
        self.timeout = timeout
        self.killed = False
        self.removed = False

    def wait(self, timeout: int) -> dict[str, int]:
        if self.timeout:
            raise TimeoutError("wait timed out")
        return {"StatusCode": 0}

    def logs(self, stdout: bool = False, stderr: bool = False) -> bytes:
        if stdout:
            return b"1 passed"
        if stderr:
            return b""
        return b""

    def kill(self) -> None:
        self.killed = True

    def remove(self, force: bool = False) -> None:
        self.removed = True


class FakeContainers:
    """Capture sandbox container settings."""

    def __init__(self, timeout: bool = False) -> None:
        self.timeout = timeout
        self.container = FakeContainer(timeout)
        self.settings: dict[str, Any] = {}

    def run(self, _image: str, **settings: Any) -> FakeContainer:
        self.settings = settings
        return self.container


class FakeClient:
    """Docker client double."""

    def __init__(self, timeout: bool = False) -> None:
        self.containers = FakeContainers(timeout)
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_sandbox_applies_isolation_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Container settings enforce no network, limits, read-only root, and temp copy only."""
    fake_client = FakeClient()
    fake_docker = type(
        "FakeDocker",
        (),
        {"from_env": staticmethod(lambda: fake_client)},
    )
    monkeypatch.setitem(__import__("sys").modules, "docker", fake_docker)

    result = run_in_sandbox(
        {"sample.py": "print('ok')"},
        ["python", "-m", "pytest", "-q"],
        timeout=30,
    )

    settings = fake_client.containers.settings
    assert result["passed"] is True
    assert settings["network_disabled"] is True
    assert settings["read_only"] is True
    assert settings["user"] == "10001:10001"
    assert settings["pids_limit"] == 128
    assert settings["security_opt"] == ["no-new-privileges"]
    assert settings["cap_drop"] == ["ALL"]
    assert "/src" in next(iter(settings["volumes"].values())).values()


def test_sandbox_timeout_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    """An infinite-loop container is killed and reported as timed out."""
    fake_client = FakeClient(timeout=True)
    fake_docker = type(
        "FakeDocker",
        (),
        {"from_env": staticmethod(lambda: fake_client)},
    )
    monkeypatch.setitem(__import__("sys").modules, "docker", fake_docker)

    result = run_in_sandbox(
        {"loop.py": "while True:\n    pass\n"},
        ["python", "loop.py"],
        timeout=1,
    )

    assert result["timed_out"] is True
    assert result["exit_code"] == 124
    assert fake_client.containers.container.killed is True
