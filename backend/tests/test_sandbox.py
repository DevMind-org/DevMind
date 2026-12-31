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
        self.wait_timeout: int | None = None

    def wait(self, timeout: int) -> dict[str, int]:
        self.wait_timeout = timeout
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
        self.image: str | None = None
        self.settings: dict[str, Any] = {}

    def run(self, image: str, **settings: Any) -> FakeContainer:
        self.image = image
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
    assert settings["environment"]["TMPDIR"] == "/work"
    assert {"uid=10001", "gid=10001", "mode=0700", "rw", "nodev", "nosuid", "size=64m"} <= set(
        settings["tmpfs"]["/work"].split(",")
    )
    assert settings["pids_limit"] == 128
    assert settings["security_opt"] == ["no-new-privileges"]
    assert settings["cap_drop"] == ["ALL"]
    assert "/src" in next(iter(settings["volumes"].values())).values()


@pytest.mark.integration
def test_real_sandbox_runs_pytest_as_unprivileged_user() -> None:
    """Exercise the actual copy to /work followed by pytest and temporary file creation."""
    result = run_in_sandbox(
        {
            "user.py": "answer = 42\n",
            "test_user.py": (
                "import os, stat, user\n"
                "def test_user(tmp_path):\n"
                "    work = os.stat('/work')\n"
                "    assert work.st_uid == os.geteuid() == 10001\n"
                "    assert work.st_gid == os.getegid() == 10001\n"
                "    assert stat.S_IMODE(work.st_mode) == 0o700\n"
                "    (tmp_path / 'output').write_text(str(user.answer))\n"
                "    assert user.answer == 42\n"
            ),
        },
        ["python", "-m", "pytest", "-q"],
    )
    assert result["passed"] and "1 passed" in result["stdout"], result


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


def test_sandbox_reads_image_memory_and_timeout_from_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sandbox configuration comes from Settings instead of hard-coded values."""
    from types import SimpleNamespace

    import backend.security.sandbox as sandbox_module

    fake_client = FakeClient()
    fake_docker = type(
        "FakeDocker",
        (),
        {"from_env": staticmethod(lambda: fake_client)},
    )
    monkeypatch.setitem(__import__("sys").modules, "docker", fake_docker)
    monkeypatch.setattr(
        sandbox_module,
        "get_settings",
        lambda: SimpleNamespace(
            sandbox_image="custom-sandbox:test",
            sandbox_mem_mb=256,
            sandbox_timeout_s=12,
        ),
    )

    run_in_sandbox({"sample.py": "print('ok')"}, ["python", "sample.py"])

    assert fake_client.containers.image == "custom-sandbox:test"
    assert fake_client.containers.settings["mem_limit"] == "256m"
    assert fake_client.containers.container.wait_timeout == 12
