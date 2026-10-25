# Decisions Log

> **For Copilot:** These are settled choices. Do NOT suggest replacing them or re-open them. If you think one is wrong, say so in one sentence and wait for the user to decide. Do not change anything on your own.
>
> **For the team:** Add a new entry whenever you make a technical choice. Never delete old entries. If a decision changes, mark the old one `Superseded by D-xxx` and add a new one.

Format: ID | Status | Decision | Why | Alternatives rejected | Consequences

---

## D-001: Build the workflow first, AI quality later
- **Status:** Accepted
- **Decision:** The project is built in two parts. Part 1 (roadmap Phases 0 to 13) makes the full pipeline work end to end with base models. Part 2 (Phases 14 to 18) covers benchmarking, fine-tuning, quantization, and ablations.
- **Why:** A working platform is needed before there is anything meaningful to fine-tune or measure. Model quality problems are easier to see once the whole pipeline runs.
- **Alternatives rejected:** Fine-tuning and benchmarking in parallel with the platform (too many moving parts, hard to debug).
- **Consequences:** In Part 1, bad answers, missed bugs, and invalid tests are acceptable. Do not build evaluation, metrics, or fine-tuning code until Part 2 starts. Token counts and latency are still recorded per call, because it is cheap and helps Part 2.

## D-002: Small Language Models served locally with Ollama
- **Status:** Accepted
- **Decision:** Qwen and Phi (small variants) are served through Ollama and accessed only via `models/serving/`.
- **Why:** The spec requires SLMs and low-resource inference. Ollama runs locally with little setup and a simple HTTP API.
- **Alternatives rejected:** Hosted APIs (against the spec's goal), vLLM or llama.cpp directly (more setup, not needed yet).
- **Consequences:** Ollama runs on the host (not in docker-compose). The backend reaches it via `OLLAMA_BASE_URL`. Model tags live in `models/serving/model_config.py`.

## D-003: Backend is FastAPI, Python 3.11+, PostgreSQL, Redis
- **Status:** Accepted
- **Decision:** FastAPI (async) with PostgreSQL for persistent data and Redis for run status and live events. SQLAlchemy async with no migration tool.
- **Why:** FastAPI is required by the spec. Postgres stores runs, steps, and audit data. Redis gives simple pub/sub for WebSocket progress.
- **Alternatives rejected:** SQLite (weak for concurrent runs and audit), Celery (extra complexity; FastAPI background tasks are enough for now).
- **Consequences:** No migration tool. Tables are created with `create_all`; schema changes mean editing the model and running `make reset-db`.

## D-004: LangGraph orchestrates the agents
- **Status:** Accepted
- **Decision:** All agents are LangGraph graphs with a shared typed state. A parent orchestrator graph chains them.
- **Why:** Required by the spec. Supports conditional edges (debug loop), interrupts (human approval), and traceable steps.
- **Alternatives rejected:** Plain Python function chains, other agent frameworks.
- **Consequences:** LangGraph moves fast. Pin the version and check the docs before using any API from memory.

## D-005: Six agents, one folder each, same structure
- **Status:** Accepted
- **Decision:** Code Analysis, Test Generation, Debug, Review, DevOps, and Documentation. Each has `prompts.py`, `schemas.py`, `nodes.py`, `graph.py`. A separate `report` module builds the final report.
- **Why:** Consistent pattern makes Copilot output predictable and reviewable.
- **Alternatives rejected:** One large multi-purpose agent (kept only as a Part 2 ablation: single-agent vs multi-agent).
- **Consequences:** Six agents. The Documentation agent is built after the other five and before the orchestrator (Phase 7b).

## D-006: Every agent call goes through a single runtime wrapper and the security layer
- **Status:** Accepted
- **Decision:** Agents use only `call_llm()` and `call_tool()` from `backend/agents/runtime.py`. The wrapper routes everything through `backend/security/`: policy check, secret redaction, input guardrail, execute, output guardrail, audit log.
- **Why:** Security is a graded part of the project. A single choke point is easier to enforce and test than checks scattered across agents.
- **Alternatives rejected:** Per-agent security checks (inconsistent), adding security at the end (expensive retrofit).
- **Consequences:** The wrapper exists from Phase 3, even before the security layer is real. Security is built in Phase 4, right after the first agent.

## D-007: Generated code runs only in a Docker sandbox
- **Status:** Accepted
- **Decision:** Tests and generated code run in isolated containers: no network, read-only filesystem, non-root, resource limits, hard timeout, temporary code copy only.
- **Why:** The spec requires sandboxed execution, and model-generated code is untrusted.
- **Alternatives rejected:** Running tests in the backend container or on the host.
- **Consequences:** A dedicated sandbox image lives in `devops/sandbox/`. No host mounts, no Docker socket in the sandbox.

## D-008: MCP for external tools; GitHub and SonarQube first, Semgrep not planned
- **Status:** Accepted
- **Decision:** External tools are reached through MCP. GitHub (read-only by default) and SonarQube (already running in two Docker containers) are the first servers. Semgrep is not planned for now.
- **Why:** The spec requires MCP with controlled tool access. SonarQube already covers static analysis and quality gates.
- **Alternatives rejected:** Calling GitHub or SonarQube REST APIs directly from agents (bypasses the policy layer).
- **Consequences:** Semgrep may be added in Phase 12 only if time allows. GitHub write tools always require human approval.

## D-009: Agents suggest, humans apply
- **Status:** Accepted
- **Decision:** Fixes are returned as patch text. Pushes, merges, comments, deploys, and deletions are pending approvals, never automatic.
- **Why:** The spec lists "Excessive Agent Autonomy" as a threat and requires human approval for sensitive operations.
- **Alternatives rejected:** Auto-applying fixes or auto-commenting on PRs.
- **Consequences:** The dashboard needs an approvals queue (Phase 9).

## D-010: Frontend is React + TypeScript (strict), plain and functional first
- **Status:** Accepted
- **Decision:** Vite, React, TypeScript strict, REST plus one WebSocket for live progress. No UI or state library unless approved.
- **Why:** Required by the spec. Functionality matters more than polish at this stage.
- **Alternatives rejected:** Adding a UI kit or state library up front.
- **Consequences:** If a library is added later, record it here first.

## D-011: Fine-tuning, quantization, and evaluation are deferred
- **Status:** Accepted
- **Decision:** Unsloth with LoRA/QLoRA, quantization experiments, benchmarks, metrics, and ablations are Part 2 only. The `research/` and `evaluation/` folders exist but stay almost empty, except `evaluation/benchmarks/sample-project/`, which is just a small test fixture.
- **Why:** See D-001.
- **Alternatives rejected:** Starting data collection early.
- **Consequences:** Copilot must not create code in those folders during Part 1.

## D-012: Tooling and process
- **Status:** Accepted
- **Decision:** `ruff` and `pytest` for Python, `tsc` and ESLint for the frontend, a `Makefile` with `up`, `down`, `test`, `lint`, `format`. Dependencies pinned. One phase at a time from `docs/roadmap.md`, commit before every Copilot Agent-mode task, and always review the diff.
- **Why:** Consistent checks let Copilot verify its own work and keep changes small.
- **Alternatives rejected:** None, standard practice.
- **Consequences:** No new library without a decision entry or an explicit request.

---

## D-013: Ollama on the host
- **Status:** Accepted
- **Decision:** Ollama runs on the host with qwen2.5-coder and phi4-mini already pulled. More models are added only in Part 2.
- **Why:** The host already has the Ollama models available, and host Ollama avoids adding an unnecessary container.
- **Alternatives rejected:** Running Ollama in docker-compose.
- **Consequences:** The backend connects to the host Ollama service using `OLLAMA_BASE_URL`; model definitions live in `models/serving/model_config.py`.

## D-014: LLMOps
- **Status:** Accepted
- **Decision:** Use the project's own tables (`agent_steps`) for LLMOps in Part 1. Reconsider MLflow in Part 2 for fine-tuning and experiment tracking. Langfuse is not planned.
- **Why:** Part 1 focuses on getting the workflow working without adding a separate tracking service.
- **Alternatives rejected:** Adding Langfuse or MLflow in Part 1.
- **Consequences:** Store per-call metadata and agent trajectories in `agent_steps`; revisit MLflow only in Part 2.

## Open questions (decide, then move to an entry above)

- **Q-005:** Where will the `ai-review` GitHub Action run: this repo only, or a template for other repos? (Decide in Phase 10.)

## New entry template

```
## D-0XX: Short title
- **Status:** Proposed | Accepted | Superseded by D-0YY
- **Decision:**
- **Why:**
- **Alternatives rejected:**
- **Consequences:**
```