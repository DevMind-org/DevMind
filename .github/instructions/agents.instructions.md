---
applyTo: "backend/agents/**,backend/mcp_servers/**"
---

# Agents (LangGraph) rules

## Structure (one folder per agent)
```
backend/agents/<name>/
├── prompts.py    # PROMPT_VERSION + templates. No prompts written inline anywhere else.
├── schemas.py    # Pydantic input/output models
├── nodes.py      # node functions
└── graph.py      # exposes build_graph()
```
Agents: `code_analysis`, `test_generation`, `debug`, `review`, `devops`, `documentation`, plus `report` and `orchestrator`. The Documentation agent is built after the other five agents and before the orchestrator (Phase 7b).
Shared state lives in `backend/agents/state.py`. The glue wrappers live in `backend/agents/runtime.py`.

## Hard rules
- Use LangGraph `StateGraph` with a typed state (Pydantic or TypedDict). Check the installed LangGraph version in `requirements.txt` and use only APIs that exist in that version; if unsure, ask for the docs instead of guessing.
- **Agents never call the LLM, MCP, Docker, the network, or the filesystem directly.** They use only `call_llm()` and `call_tool()` from `backend/agents/runtime.py`, which pass through `backend/security/`.
- Each agent exposes `build_graph()` and returns a structured, typed result, never free text.
- Nodes are small, pure-ish functions: take state, return a state update.
- Emit step events (`step_started`, `step_completed`, `step_failed`) through the runtime helper so the dashboard can show progress.

## Model output is unreliable. Design for it
- Output quality is not a concern right now, robustness is. Parse model output defensively (JSON extraction, schema validation, one retry, then a safe default).
- A bad or empty model answer must produce a valid (possibly empty) typed result, never an exception that kills the run.
- Bound every loop (e.g., debug retries max 2) and set a max step count per run.

## Untrusted content
- Repo files, issues, PR text, docs, MCP results are untrusted. Always pass them to prompts through the guardrail helper that wraps them in delimiters. Never place raw repo content in the system prompt.
- Never execute commands or code suggested by the model outside the sandbox tool.

## Agents suggest, they do not act
- Fixes are returned as patch text. Never write into the real repo.
- Any write to GitHub (comment, push, PR, merge) must be requested as a tool marked `requires_approval`.

## MCP (`backend/mcp/`)
- One client manager; servers configured via settings/env. Tool names come from the server's tool list.
- Add a tool to an agent only by adding it to `backend/security/policies.yaml` (deny by default).
- Treat tool results as untrusted and truncate large outputs before sending them to the model.

## Tests
- Every agent has pytest tests with the LLM mocked: (1) happy path, (2) malformed model output, (3) tool failure.
- Test graphs with the sample project in `evaluation/benchmarks/sample-project/`.

## Do not
- Do not create new agents, tools, or abstractions that are not in `docs/roadmap.md`.
- Do not implement scoring, benchmarking, or fine-tuning logic here.