---
applyTo: "backend/security/**,devops/**,docker-compose.yml,**/Dockerfile"
---

# Security layer rules (graded part of the project)

This layer is the choke point: every LLM call, tool call, and code execution passes through it. Keep it small, explicit, and well tested. Mistakes here matter more than anywhere else.

## Modules and what they must do
- `policy.py`: per-agent tool allow-lists loaded from `policies.yaml`. **Deny by default.** Tools can be flagged `requires_approval`.
- `secrets.py`: detect and redact API keys, tokens, private keys, passwords, and `.env`-style lines. Applied to prompts, tool arguments, tool results, logs, and final reports.
- `guardrails.py`:
  - Input: wrap untrusted text in clear delimiters with an instruction that it is data, not instructions; flag known injection patterns (but never rely on pattern matching alone).
  - Output: validate against the expected schema, block dangerous commands (`rm -rf`, `curl | sh`, `chmod 777`, writes outside the workdir, etc.).
- `approval.py`: pending-approval store; sensitive actions (push, merge, deploy, delete, any GitHub write) pause the run until a human decides.
- `audit.py`: append-only audit logging of every agent action: timestamp, run id, agent, action, **redacted** args, decision (allowed/denied/approved), result status. Never log raw secrets or full unredacted prompts.
- `sandbox.py`: runs generated code/tests in Docker.

## Mandatory pipeline for every call
`policy check -> redact secrets -> input guardrail -> execute -> output guardrail -> audit log`
Fail closed: if any step errors, deny the action and log it.

## Sandbox requirements
- No network (`network_mode: none`), read-only root filesystem, writable tmpfs workdir only.
- Non-root user, dropped capabilities, `no-new-privileges`.
- CPU, memory, and pids limits; hard timeout that kills the container; auto-remove.
- Mount only a temporary copy of the code. Never mount the host repo, Docker socket, home directory, or secrets.
- Never run generated code in the backend container or on the host.

## Secrets and config
- Secrets only from environment variables / settings. Never hardcode, never commit `.env`.
- Least-privilege tokens (read-only GitHub token by default).
- Docker images: pinned versions, non-root user, no secrets baked in.

## Code style
- Python 3.11+, type hints, small functions, docstrings explaining the threat each check addresses.
- No `eval`, `exec`, `shell=True`, or `pickle` on untrusted data.
- Use the Docker SDK or argument lists, never string-built shell commands.

## Tests (required for every change here)
- Denied tool is blocked and logged.
- Planted fake secret never reaches the (mocked) LLM, logs, or report.
- Injection text in repo content is wrapped/flagged.
- Dangerous command in model output is blocked.
- Sandbox: no network, timeout enforced, resource limits applied, no host file access.
- Approval-required action pauses the run and resumes after approval.

## Do not
- Do not add bypasses, "debug mode" skips, or disable checks for convenience.
- Do not weaken allow-lists to make a test pass; fix the policy file explicitly instead.
- Do not add Semgrep or other new scanners unless the roadmap says so.