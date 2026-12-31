"""Docker-backed execution isolation for generated code."""

from __future__ import annotations

import re
import tempfile
import time
from pathlib import Path
from typing import Any

from backend.app.config import get_settings
from backend.security.secrets import redact_text

DEFAULT_SANDBOX_IMAGE = "efficient-slm-sandbox:local"
MAX_OUTPUT_CHARS = 20_000


def _truncate(value: str) -> str:
    """Bound stdout and stderr stored in results and audit logs."""
    if len(value) <= MAX_OUTPUT_CHARS:
        return value
    return value[:MAX_OUTPUT_CHARS] + "\n[OUTPUT TRUNCATED]"


def run_in_sandbox(
    files: dict[str, str],
    command: list[str],
    timeout: int | None = None,
) -> dict[str, Any]:
    """Copy source into a temporary directory and run it in an isolated container."""
    settings = get_settings()
    if timeout is None:
        timeout = settings.sandbox_timeout_s
    if not files:
        raise ValueError("Sandbox requires at least one source file")
    if (
        not command
        or len(command) > 16
        or any(not isinstance(part, str) or not part or "\x00" in part for part in command)
    ):
        raise ValueError("Invalid sandbox command")
    if timeout < 1 or timeout > 300:
        raise ValueError("Sandbox timeout must be between 1 and 300 seconds")

    sandbox_image = settings.sandbox_image or DEFAULT_SANDBOX_IMAGE
    memory_limit = f"{settings.sandbox_mem_mb}m"

    try:
        import docker
    except ModuleNotFoundError as exc:
        raise RuntimeError("Docker SDK is not installed") from exc

    with tempfile.TemporaryDirectory(prefix="efficient-slm-sandbox-") as temp_dir:
        source_dir = Path(temp_dir) / "src"
        source_dir.mkdir()
        for relative_path, content in files.items():
            if not isinstance(relative_path, str) or not isinstance(content, str):
                raise ValueError("Sandbox files must map relative paths to text")
            if (
                ":" in relative_path
                or "\\" in relative_path
                or any(
                    re.match(r"(?i)^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", part)
                    or part.rstrip(" .") != part
                    for part in relative_path.split("/")
                )
            ):
                raise ValueError("Sandbox files must stay under the work directory")
            target = (source_dir / relative_path).resolve()
            if source_dir.resolve() not in target.parents:
                raise ValueError("Sandbox file paths must stay under the work directory")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        client = docker.from_env()
        container = None
        started = time.monotonic()
        timed_out = False
        try:
            container = client.containers.run(
                sandbox_image,
                command=[
                    "python",
                    "-c",
                    (
                        "import os, shutil, subprocess, sys\n"
                        "for root, dirs, files in os.walk('/src'):\n"
                        " rel = os.path.relpath(root, '/src')\n"
                        " dst = '/work' if rel == '.' else os.path.join('/work', rel)\n"
                        " os.makedirs(dst, exist_ok=True)\n"
                        " for name in files:\n"
                        "  shutil.copyfile(os.path.join(root, name), os.path.join(dst, name))\n"
                        "sys.exit(subprocess.run(sys.argv[1:], cwd='/work', check=False).returncode)"
                    ),
                    *command,
                ],
                detach=True,
                network_disabled=True,
                read_only=True,
                user="10001:10001",
                working_dir="/work",
                mem_limit=memory_limit,
                nano_cpus=1_000_000_000,
                pids_limit=128,
                log_config={"Type": "json-file", "Config": {"max-size": "1m", "max-file": "1"}},
                # The mount hides the image's /work ownership. Give only the
                # sandbox user write access, including pytest's temporary files.
                tmpfs={"/work": "rw,nosuid,nodev,uid=10001,gid=10001,mode=0700,size=64m"},
                environment={"TMPDIR": "/work"},
                volumes={source_dir.as_posix(): {"bind": "/src", "mode": "ro"}},
                security_opt=["no-new-privileges"],
                cap_drop=["ALL"],
                remove=False,
            )
            status = container.wait(timeout=timeout)
            exit_code = status["StatusCode"]
            stdout = container.logs(stdout=True, stderr=False).decode("utf-8", "replace")
            stderr = container.logs(stdout=False, stderr=True).decode("utf-8", "replace")
            elapsed_ms = int((time.monotonic() - started) * 1000)
        except Exception as exc:
            if container is not None:
                try:
                    container.kill()
                except Exception:
                    pass
            elapsed_ms = int((time.monotonic() - started) * 1000)
            if (
                isinstance(exc, TimeoutError)
                or "timeout" in exc.__class__.__name__.lower()
                or elapsed_ms >= (timeout * 900)
            ):
                exit_code = 124
                stdout = ""
                stderr = "Sandbox execution timed out"
                timed_out = True
                # Container cleanup happens in finally, and a timeout is a valid
                # bounded execution result rather than an infrastructure error.
                client.close()
                return {
                    "exit_code": exit_code,
                    "passed": False,
                    "stdout": _truncate(redact_text(stdout)),
                    "stderr": _truncate(redact_text(stderr)),
                    "elapsed_ms": elapsed_ms,
                    "timed_out": timed_out,
                }
            raise RuntimeError(f"Sandbox execution failed: {redact_text(str(exc))}") from exc
        finally:
            if container is not None:
                try:
                    container.remove(force=True)
                except Exception:
                    pass
            client.close()

    return {
        "exit_code": exit_code,
        "passed": exit_code == 0,
        "stdout": _truncate(redact_text(stdout)),
        "stderr": _truncate(redact_text(stderr)),
        "elapsed_ms": elapsed_ms,
        "timed_out": False,
    }
