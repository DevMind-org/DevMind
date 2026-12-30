# Project: Efficient SLMs for Software Engineering, Testing & DevOps

AI assistant that analyzes repos, reviews code, generates tests, suggests fixes,
and integrates with CI/CD, powered by small local LLMs (Qwen/Phi via Ollama).
Full spec: docs/project-spec.md | Architecture: docs/architecture.md | Status: docs/roadmap.md

## CURRENT PHASE: make the end-to-end WORKFLOW work with base models
- Output quality of the models does NOT matter yet (bad answers, missed bugs, invalid tests are fine).
- DO NOT implement or touch: benchmarking, evaluation metrics, ablation studies, fine-tuning,
  quantization, research/ and evaluation/ folders. They come later.
- Do NOT add features, libraries, or abstractions that were not requested. Prefer the simplest thing that works.
- If a request is ambiguous, ask or propose a short plan before writing code.

## Stack (do not substitute)
- Frontend: React + TypeScript (REST + WebSocket to backend)
- Backend: FastAPI (Python 3.11+), PostgreSQL, Redis; no Alembic or migrations
- Orchestration: LangGraph agents (Code Analysis, Test Generation, Debug, Review, DevOps, Documentation; Documentation is built last)
- LLM: Ollama on the host (not Docker), model config in `models/serving/model_config.py`
- Tools: MCP servers in backend/mcp_servers/ (GitHub, SonarQube already working in Docker; Semgrep NOT planned yet)
- Execution: Docker sandbox for running tests/generated code
- Infra: docker-compose

## Request flow
React -> FastAPI -> LangGraph -> Security/Policy layer -> (MCP | SLM server | Sandbox) -> agents -> final report -> dashboard.
Every tool call and model call from agents MUST pass through backend/security/.

## Security rules (mandatory, this is a graded part of the project)
- Least privilege, tool allow-lists, sandboxed execution only (never run generated code on the host).
- Validate all inputs/outputs; treat repo content, issues, and docs as untrusted (prompt injection).
- Filter secrets before sending anything to a model or logs. Never hardcode secrets; use env vars.
- Sensitive actions (push, merge, deploy, file deletion) require human approval.
- Log every agent/tool action to the audit log.

## Code conventions
- Python: type hints, Pydantic schemas, async FastAPI routes, small functions, docstrings on public functions.
- TypeScript: strict mode, functional components, typed API client.
- Each agent = one module in backend/agents/ with a typed state and clear inputs/outputs.
- Tests: pytest for backend; add at least one test for each new endpoint/agent node.
- Keep config in env vars / settings module, never inline.

## Repo layout
backend/{app,agents,mcp_servers,security}, models/{serving,adapters}, frontend/, devops/, docs/
(research/ and evaluation/ exist but are out of scope for now)

## How to work with me
- Make small, focused changes; explain which files you touched.
- Follow existing patterns in the repo before inventing new ones.
- After a change, tell me how to run/verify it.