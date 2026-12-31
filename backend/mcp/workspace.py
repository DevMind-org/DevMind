"""An ephemeral MCP server with capabilities scoped to one authorized workflow."""

import asyncio
import json
import httpx
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session

from backend.app.adapter_sources import repository_files
from backend.security.audit import create_audit_logger
from backend.security.verification import example, verify
from backend.security.guardrails import find_prompt_injection_signals
from backend.security.secrets import redact_object

PERMISSIONS = {
    "ingest": {"snapshot", "history", "documentation", "issues"},
    "test_generation": {"pytest_run"},
    "debug": {"pytest_run"},
    "deployment": {"preview"},
}


async def invoke(
    agent,
    name,
    run_id,
    *,
    url=None,
    local_files=None,
    language="python",
    history=None,
    files=None,
    revision=None,
    approved=None,
):
    """Never accept a command, SQL, host path or arbitrary URL from the model."""
    server = FastMCP("DevMind")
    logger = create_audit_logger()

    async def log(status, decision="allowed"):
        await logger.log_event(
            run_id=run_id,
            agent=agent,
            action="mcp." + name,
            status=status,
            decision=decision,
            args={"revision": revision},
        )

    if name not in PERMISSIONS.get(agent, set()):
        await log("blocked", "denied")
        raise PermissionError("Tool not granted")
    if name == "preview" and not (
        approved
        and approved.status == "consumed"
        and approved.action == "release.preview"
        and approved.run_id == run_id
        and approved.metadata.get("revision") == revision
    ):
        await log("blocked", "denied")
        raise PermissionError("A consumed preview authorization is required")

    async def tool() -> str:
        if name == "snapshot":
            if local_files is not None:
                if url or not local_files:
                    raise ValueError("Invalid local source")
                result = {"files": local_files, "source": "local folder"}
            elif not url:
                result = {"files": example(), "source": "postage fixture"}
            else:
                commit, sources = await repository_files(url, language, snapshot=True)
                result = {
                    "files": {s.name: s.content for s in sources},
                    "source": url,
                    "revision": commit,
                }
        elif name == "history":
            # The bound callback queries only the selected runs in this project.
            result = await history()
        elif name in {"documentation", "issues"}:
            if local_files is not None:
                result = []
            elif not url:
                result = (
                    ["A free shipping order still incurs a fee at the cutoff."]
                    if name == "issues"
                    else ["The WSGI service computes shipping from an integer total."]
                )
            else:
                from backend.agents.code_analysis.nodes import _github_repository

                repo = _github_repository(url)
                if not repo or any(n in {".", ".."} for n in repo):
                    raise ValueError("Invalid repository")
                base = "https://api.github.com/repos/" + "/".join(repo)
                async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
                    if name == "issues":
                        response = await client.get(base + "/issues?per_page=3")
                        response.raise_for_status()
                        result = [x["title"][:250] for x in response.json()]
                    else:
                        response = await client.get(
                            base + "/readme",
                            params={"ref": revision},
                            headers={"Accept": "application/vnd.github.raw+json"},
                        )
                        response.raise_for_status()
                        result = [response.text[:1200]]
            if find_prompt_injection_signals(str(result)):
                raise ValueError("Unsafe external context")
            result = redact_object(result)
        elif name == "pytest_run":
            result = await asyncio.to_thread(verify, files)
        elif name == "preview":
            from backend.security.sandbox import run_in_sandbox

            result = await asyncio.to_thread(
                run_in_sandbox, files, ["python", "-I", "-m", "compileall", "-q", "/work"], 15
            )
        else:
            raise PermissionError("Unknown tool")
        return json.dumps(result)

    server.add_tool(tool, name=name)
    await log("preflight")
    try:
        async with create_connected_server_and_client_session(server._mcp_server) as client:
            response = await client.call_tool(name, {})
        if response.isError:
            raise RuntimeError("MCP " + name + " unavailable or refused")
        value = json.loads(response.content[0].text)
    except Exception:
        await log("failed")
        raise
    await log("completed")
    return value
