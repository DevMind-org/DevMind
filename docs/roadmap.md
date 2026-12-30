# Roadmap

> **For Copilot:** This is the single source of truth for what to build and in what order.
> Work on ONE phase at a time, and only the CURRENT phase. Do not start the next phase early.
> Do not implement anything listed under "Out of scope". When a phase is finished, tick its boxes.
> Architecture details: `docs/architecture.md`. Full spec: `docs/project-spec.md`.

## Current status

- **Current phase:** Phase 10 (CI/CD integration)
- **Last completed phase:** Phase 9 (React dashboard and WebSocket progress), with Phase 5 live validation still pending
- **Known blockers:** GitHub/SonarQube live validation still needs tokens and a running SonarQube instance. Without a GitHub token, an approved DevOps GitHub write fails at execution time and is recorded as a step error in the (partial) final report instead of aborting the pipeline.

## Ground rules (apply to every phase)

1. **Workflow first.** Model answer quality does NOT matter yet. Bad answers, missed bugs, and invalid tests are fine. What matters is that data flows through every box of the architecture.
2. **Vertical slices.** Each phase ends with something runnable and testable end to end, even if thin.
3. **Every agent/tool/LLM call goes through `backend/security/`** from the moment the security layer exists (Phase 4). Before that, calls go through a single wrapper function so the security layer can be slotted in without refactoring.
4. **Small changes.** One phase = several small commits. Commit before every Copilot Agent-mode task.
5. **Each phase has a "Done when" check.** If it can't be verified by a command or a visible result, the phase is not done.
6. **Pin versions** in `requirements.txt` / `package.json` as soon as a library is installed.

## Out of scope for now (do NOT implement until Phase 14+)

Benchmarking, evaluation metrics (pass@k, F1, coverage scoring), ablation studies, fine-tuning (Unsloth, LoRA/QLoRA), quantization experiments, token optimization research, energy measurement, Semgrep integration, the `research/` and `evaluation/` folders.

---

## Phase 0: Repo foundation

**Goal:** A clean repo with docs and Copilot configuration in place.

**Tasks**
- [x] Create the folder structure from `docs/architecture.md` (empty folders get a `.gitkeep`).
- [x] SonarQube + MCP containers already working in Docker (validate later in Phase 5).
- [x] Add `.gitignore` (`.venv/`, `.env`, `__pycache__/`, `node_modules/`, `*.pyc`, `.pytest_cache/`, `models/adapters/*` large files).
- [x] Add `.env.example` listing every variable (see the env table in `docs/architecture.md`).
- [x] Add `.github/copilot-instructions.md` and the four `.instructions.md` files.
- [x] Add `docs/project-spec.md`, `docs/architecture.md`, `docs/roadmap.md`, `docs/decisions.md`.
- [x] Root `README.md` with project title, one-paragraph description, and a "How to run" placeholder.
- [x] Root `Makefile` with targets: `up`, `down`, `test`, `lint`, `format`.
- [x] Python tooling config: `pyproject.toml` with `ruff` and `pytest`; `mypy` optional.

**Done when:** `git status` is clean after the first commit, `make` targets exist, Copilot Chat can answer "what phase are we in?" using the instructions + roadmap.

---

## Phase 1: Backend skeleton, database, Redis, docker-compose

**Goal:** FastAPI runs in Docker next to Postgres and Redis, with a health endpoint and basic project CRUD.

**Tasks**
- [x] `docker-compose.yml` with services: `backend`, `postgres`, `redis` (keep existing SonarQube/MCP containers; do not rewrite them).
- [x] `backend/Dockerfile` (Python 3.11 slim, non-root user).
- [x] `backend/app/main.py`: FastAPI app, CORS for the frontend dev origin, router registration.
- [x] `backend/app/config.py`: Pydantic `BaseSettings` reading env vars.
- [x] `backend/app/db.py`: async SQLAlchemy engine + session dependency; create tables with `create_all` on startup.
- [x] Models: `User`, `Project`, `AnalysisRun`, `AgentStep`, `AuditLog` (see data model in architecture.md).
- [x] Add `make reset-db` to reset the database after model/schema changes.
- [x] Routes: `GET /health`, `POST/GET /projects`, `GET /projects/{id}`.
- [x] Basic auth: register/login with hashed passwords and JWT (keep it simple; no OAuth yet).
- [x] Redis client helper (used later for run status + WebSocket pub/sub).
- [x] `backend/tests/` with pytest: health test, project CRUD test, auth test.

**Done when:** `make up` starts everything; `curl localhost:8000/health` returns OK; `make test` passes; a project can be created and read back via the API (check the row in Postgres).

---

## Phase 2: Ollama client and SLM serving

**Goal:** Backend can send a prompt to Qwen/Phi through one clean client.

**Tasks**
- [x] Ollama runs on the host; configure `OLLAMA_BASE_URL`. Models are already pulled and defined in `models/serving/model_config.py`.
- [x] `models/serving/client.py`: `async generate(prompt, system=None, model=None, **params) -> LLMResponse`.
- [x] `LLMResponse` Pydantic schema: `text`, `model`, `prompt_tokens`, `completion_tokens`, `latency_ms`. (Capturing these now is cheap and makes the later evaluation phase easy.)
- [x] Structured-output helper: `generate_json(prompt, schema)` that asks for JSON, parses defensively, retries once, and returns a typed object or a clear error.
- [x] Timeout, retry, and connection-error handling.
- [x] Model selection from `model_config.py` only.
- [x] Debug endpoint `POST /llm/test` (dev only) to send a prompt and see the response.
- [x] Tests with the Ollama HTTP call mocked; one optional integration test marked `@pytest.mark.integration`.

**Done when:** `POST /llm/test` returns text from Qwen and from Phi, with token counts and latency populated.

---

## Phase 3: First agent end to end (Code Analysis)

**Goal:** One LangGraph agent runs inside the API and returns a structured result. This establishes the pattern every other agent copies.

**Tasks**
- [x] Define the shared `RunState` (TypedDict or Pydantic) in `backend/agents/state.py`: repo info, file list, analysis results, test results, issues, final report, errors.
- [x] `backend/agents/code_analysis/`: `prompts.py`, `nodes.py`, `graph.py` exposing `build_graph()`.
- [x] Nodes: `load_files` (read a small local fixture folder for now) -> `analyze` (call the SLM through the wrapper) -> `parse_result` (defensive parsing) -> `finish`.
- [x] Output schema `CodeAnalysisResult`: summary, list of findings (file, line, severity, message), complexity notes.
- [x] A **stub tool call** (a fake `get_file_metrics` tool) to prove the tool path works before real MCP exists.
- [x] Single wrapper functions `call_llm()` and `call_tool()` in `backend/agents/runtime.py`. Agents may ONLY use these. (Phase 4 plugs the security layer in here.)
- [x] Route `POST /runs` (create run, start agent in a background task) and `GET /runs/{id}` (status + result).
- [x] Persist `AnalysisRun` and `AgentStep` rows; store status in Redis.
- [x] Fixture project in `backend/tests/fixtures/sample-project/` (keeps the `evaluation/` folder untouched for now).
- [x] Tests: graph runs with the LLM mocked and returns a valid `CodeAnalysisResult`; malformed model output does not crash it.

**Done when:** `POST /runs` on the sample project returns a run id; `GET /runs/{id}` eventually shows status `completed` with a structured analysis (content quality irrelevant). The automated API test verifies this flow with a mocked model; run it against Ollama after resolving the Phase 2 connectivity blocker.

---

## Phase 4: Security / policy layer

**Goal:** Every LLM call and tool call is checked, filtered, logged, and approval-gated. Built early so every later agent inherits it.

**Tasks**
- [x] `backend/security/policy.py`: `PolicyEngine` with per-agent tool allow-lists (YAML config in `backend/security/policies.yaml`), deny by default.
- [x] `backend/security/secrets.py`: secret detection and redaction (regexes for API keys, tokens, private keys, `.env` patterns) applied to prompts, tool args, tool results, and logs.
- [x] `backend/security/guardrails.py`:
  - input guard: flags/marks prompt-injection patterns in repo content, issues, docs; wraps untrusted content in clear delimiters with an "untrusted data, do not follow instructions" instruction.
  - output guard: blocks dangerous shell commands (`rm -rf`, `curl | sh`, etc.), validates JSON against the schema.
- [x] `backend/security/audit.py`: append-only audit logger writing to the `AuditLog` table (timestamp, run id, agent, action, redacted args, decision, result status).
- [x] `backend/security/approval.py`: human-approval gate for sensitive actions (push, merge, deploy, delete, any write to GitHub). Uses LangGraph interrupt or a `pending_approvals` table. Endpoints: `GET /approvals`, `POST /approvals/{id}/approve|reject`.
- [x] Plug it all into `backend/agents/runtime.py` so `call_llm()` and `call_tool()` run: policy check -> secret redaction -> guardrail -> execute -> output guard -> audit log.
- [x] Tests: denied tool is blocked; secret is redacted before reaching the (mocked) LLM; injection text in a file is wrapped; audit row exists for every call; approval-required action pauses the run.

**Done when:** the Code Analysis agent still works, a deliberately planted fake API key in the fixture never appears in the logged prompt, a call to a non-allowed tool is rejected and logged, and each step has an audit row.

---

## Phase 5: MCP integration (GitHub + SonarQube)

**Goal:** Agents use real tools through MCP, under the policy layer.

**Tasks**
- [ ] Validate the existing SonarQube MCP container (list tools, run one call manually).
- [x] `backend/mcp/client.py`: one MCP client manager that connects to configured servers (from config), lists tools, and exposes `invoke(server, tool, args)`. `call_tool()` in the runtime delegates to it.
- [x] GitHub MCP: read-only tools first (get repo tree, read file, list PRs, list issues, get PR diff).
- [x] SonarQube MCP: read existing analysis only (no automatic scan or project creation); fetch issues, quality gate status, and metrics (complexity, duplication, code smells).
- [x] Add allow-list entries per agent/tool; mark GitHub write tools (comment, push, create PR) as `requires_approval`.
- [x] Replace the stub `get_file_metrics` and the local-fixture loader with real MCP calls (keep the local fixture as an offline fallback).
- [x] New node `ingest_repo`: given a repo URL, fetch the file tree and relevant files through GitHub MCP.
- [x] Treat all MCP results as untrusted input (guardrails apply).
- [x] Tests with fake MCP clients and optional live GitHub/SonarQube checks marked `integration`.

**Done when:** `POST /runs` with a real GitHub repo URL fetches files via GitHub MCP, SonarQube issues appear in the run result, and every MCP call appears in the audit log.

> **Status 2026-12-14:** code-complete but not validated live. Unit tests with fake MCP clients pass; no real GitHub repository or SonarQube analysis has been read yet. This phase stays open until the Done-when check is reproduced.

---

## Phase 6: Docker sandbox and Test Generation agent

**Goal:** The system can generate tests and run them safely in an isolated container.

**Tasks**
- [x] `backend/security/sandbox.py`: `run_in_sandbox(files, command, timeout)` using the Docker SDK. Container settings: no network, read-only root FS with a writable tmpfs workdir, non-root user, CPU/memory/pids limits, hard timeout, auto-remove, no host mounts except a temp copy of the code.
- [x] Sandbox image `devops/sandbox/Dockerfile` (Python + pytest + coverage preinstalled; JS image later if needed).
- [x] `backend/agents/test_generation/`: nodes `select_targets` -> `generate_tests` -> `write_tests` (into the sandbox copy, never the host repo) -> `run_tests` -> `collect_results`.
- [x] Output schema `TestRunResult`: generated test files, pass/fail counts, failing test names, stdout/stderr (redacted, truncated), coverage % if available.
- [x] Generated code is only executed via the sandbox. Add a test proving the sandbox has no network and respects the timeout.
- [x] Tool registration: sandbox exposed as a tool `sandbox.run_tests` through `call_tool()` (so policy + audit apply).

**Done when:** on the sample project, the agent generates tests (valid or not), runs them in a Docker container, and returns pass/fail counts; an infinite-loop test is killed by the timeout; no files are written to the host repo.

> **Status 2026-12-14:** sandbox isolation, timeout, API wiring and graph execution are verified. The real Qwen run still returned zero generated test files, so the generation prompt/schema needs one more pass. A deterministic smoke-test fallback now guarantees that pytest executes at least one generated test.

---

## Phase 7: Debug, Review, and DevOps agents

**Goal:** The remaining three agents exist with the same pattern as Phases 3 and 6.

**Tasks**
- [x] **Debug agent** (`backend/agents/debug/`): input = failing tests + code; output = `FixSuggestion` list (file, diff/patch text, explanation). Suggestions only; it never applies patches to the real repo. Bounded retry loop (max 2) that regenerates and re-runs in the sandbox.
- [x] **Review agent** (`backend/agents/review/`): input = code/PR diff + analysis + SonarQube issues; output = `ReviewResult` (comments with file/line/severity, overall verdict, maintainability notes).
- [x] **DevOps agent** (`backend/agents/devops/`): input = repo + run results; output = `DevOpsResult` (CI workflow suggestions, Dockerfile/pipeline observations, deployment-readiness checklist, proposed PR comment text). Any action that writes to GitHub is a pending approval, never executed automatically.
- [x] Each has `prompts.py`, `nodes.py`, `graph.py`, typed schemas, and pytest tests with a mocked LLM.
- [x] Add allow-list entries for each agent in `policies.yaml`.

**Done when:** each agent can run alone on the sample project and return its typed result; the DevOps agent's GitHub-write proposal shows up in `GET /approvals` instead of executing.

> **Status 2026-12-14:** all four done-when checks reproduced. Review, Debug, DevOps each returned a typed result with Qwen; the DevOps proposal created a pending approval and was not executed (also covered by `backend/tests/test_devops.py`). Old empty folders `code_review/` and `debugging/` were renamed to `review/` and `debug/`.

---

## Phase 7b: Documentation agent

**Goal:** Add the sixth agent after the other five and before the orchestrator.

**Tasks**
- [x] Add `backend/agents/documentation/` with the same structure as the other agents: `prompts.py`, `schemas.py`, `nodes.py`, `graph.py`.
- [x] Input: code, analysis, and review results.
- [x] Output: `DocumentationResult` (README sections, docstring suggestions, API notes).
- [x] Add its allow-list to `policies.yaml`.
- [x] Add tests with a mocked LLM.

**Done when:** it runs alone on the sample project and returns a typed result.

> **Status 2026-12-14:** reproduced with Qwen on the sample project; the report contains README sections, docstring suggestions, and API notes.

---

## Phase 8: Orchestrator graph and final report

**Goal:** One LangGraph graph chains all agents into the full pipeline and produces a report.

**Pipeline:** `ingest_repo` -> `code_analysis` -> `review` -> `test_generation` -> `run_tests` -> (if failures) `debug` (max 2 loops) -> `quality_assessment` (SonarQube) -> `devops` -> `documentation` -> `report` -> `END`.

**Tasks**
- [x] `backend/agents/orchestrator/graph.py`: parent graph using the agent node sequences and the shared `RunState`.
- [x] Conditional edges: skip `debug` when all tests pass; stop the loop at max retries; route to an `error_report` node on fatal failure so a partial report is still produced.
- [x] Per-step status events published to Redis (`run:{id}:events`) for the dashboard later: `step_started`, `step_completed`, `step_failed`, `approval_required`, `run_completed`.
- [x] `backend/agents/report/`: aggregate everything into a `FinalReport` schema (summary, findings, review, tests, fixes, quality gate, DevOps recommendations, documentation result, audit summary, per-step token counts and latency).
- [x] Endpoint `GET /runs/{id}/report` (JSON) and optional Markdown export (`/report.md`).
- [x] Run cancellation: `POST /runs/{id}/cancel`.
- [x] Resumability: a run paused for approval resumes after the approval decision (LangGraph checkpoint; the approved request is consumed once).
- [x] Tests: full pipeline with all LLM calls mocked; failure in one node still yields a partial report.

**Done when:** a single `POST /runs` with a repo URL executes the whole pipeline and `GET /runs/{id}/report` returns a complete `FinalReport` (even if the content is low quality).

> **Status 2026-12-14:** reproduced end to end. Mocked pipeline tests cover report/Markdown, partial reports, cancel, debug routing, and approval pause/resume/reject. A live run with Qwen + sandbox paused on the DevOps GitHub-comment approval, resumed after approval, and finished `completed` with a `partial` report (the approved GitHub write failed without `GITHUB_TOKEN` and a documentation call timed out; both are recorded as step errors, nothing was lost silently).

---

## Phase 9: React dashboard and WebSocket progress

**Goal:** A developer can drive everything from the browser.

**Tasks**
- [x] `frontend/` scaffold with Vite + React + TypeScript (strict). Add a typed API client (generated from FastAPI's OpenAPI schema if possible).
- [x] Backend WebSocket endpoint `WS /runs/{id}/events` that relays Redis pub/sub events.
- [x] Pages: Login, Projects list, New run (repo URL + options), Run detail (live pipeline progress), Report view, Approvals queue, Audit log view.
- [x] Report view sections: summary, code analysis findings, review comments, generated tests + results, fix suggestions (diff viewer), SonarQube quality gate, DevOps recommendations, and documentation suggestions.
- [x] Pipeline visualization: a simple step list/graph showing each agent's status (pending/running/done/failed).
- [x] Approve/reject buttons for pending sensitive actions.
- [x] Basic error and loading states. No design polish yet.
- [x] Frontend `Dockerfile` and a `frontend` service in docker-compose.

**Done when:** from the browser you can log in, start a run, watch steps progress live, approve a pending action, and read the final report.

> **Status 2026-12-14:** reproduced end to end. `npm run typecheck` and `npm run build` pass; the typed client uses types generated from the backend OpenAPI (`npm run gen:api`). Backend WebSocket relay + tests pass (auth via header or `access_token` query, owner-scoped). A live browser-equivalent run (register → project → run → WebSocket events → approval → resume → report) completed with 41 relayed events. One real bug was found and fixed by the live test: `Depends(get_redis)` cannot inject `Request` in a WebSocket chain, so the handler reads Redis from `app.state`. Also added `GET /runs` (owner-scoped run history) used by the Projects page. The served app is available at `http://localhost:5173` via `docker compose up frontend`.

---

## Phase 10: CI/CD integration

**Goal:** The assistant runs automatically on pull requests.

> **Re-scoped 2026-12-30 (see `docs/ci-cd.md`):** Phase 10 is split into
> 10A (repo CI + secrets docs, done), 10B (controlled template/artifact
> demo once the backend is reachable + service auth exists) and 10C
> (webhook + blocking SonarQube gate + opt-in PR comment, needs a real
> deployment). A hosted runner cannot reach a `localhost` backend, and
> DevOps is local-only by design — no automatic remote comments.

**Tasks**
- [x] `.github/workflows/ci.yml` for the project itself: lint, backend tests, frontend build/typecheck. **(10A, done)**
- [ ] `.github/workflows/ai-review.yml` as an *enabled* PR integration: on pull request, call the backend `POST /runs` with the PR info, wait for the report, and post a summary comment. **(10B/10C — template only for now, inert by default in 10A)**
- [ ] Webhook endpoint `POST /webhooks/github` with signature verification (HMAC), so GitHub can trigger runs. **(10C — requires a reachable HTTPS backend)**
- [ ] Quality gate step: fail the workflow when SonarQube quality gate fails (configurable). **(10B/10C — advisory first, then blocking; distinct scanner token)**
- [x] Document required secrets and token scopes (least privilege) — see `docs/ci-cd.md`. **(10A, done)**

**Done when (10A):** every push/PR runs backend lint+tests and frontend typecheck+build in GitHub Actions, and secrets/scopes are documented. The original full criterion (PR → run → comment on the PR) belongs to 10C.

---

## Phase 11: LLMOps basics

**Goal:** Visibility into what the system is doing. Keep it light.

**Tasks**
- [ ] Persist per-call metadata: model name/tag, prompt version id, prompt/completion tokens, latency, run id, agent.
- [ ] Prompt versioning: each agent's `prompts.py` has a `PROMPT_VERSION` constant recorded with every call.
- [ ] Agent trajectory view: ordered steps per run (already stored as `AgentStep`); expose via `GET /runs/{id}/trace`.
- [ ] Simple metrics endpoint or page: tokens per run, latency per agent, failures per agent.

**Done when:** for any run you can see which model, prompt version, tokens, and latency each step used.

---

## Phase 12: Security hardening and tests

**Goal:** Demonstrate the LLM security section of the spec.

**Tasks**
- [ ] Prompt-injection test cases: malicious comment in source code, poisoned README, hostile issue text, malicious PR description. Confirm the agent does not follow them and the attempt is logged.
- [ ] Secret-leak tests: fake credentials in repo files do not reach the model, logs, or the report.
- [ ] Dangerous-command tests: model output containing destructive shell commands is blocked.
- [ ] Excessive-permission tests: agent calling a tool outside its allow-list is denied.
- [ ] Sandbox escape sanity tests: no network, no host filesystem access, resource limits enforced.
- [ ] Dependency scanning in CI (e.g., `pip-audit`, `npm audit`) for supply-chain risk.
- [ ] Optional: add Semgrep MCP/tool (was "not planned yet"); do this only if everything above is done.
- [ ] Write `docs/security.md` mapping each threat in the spec section 3 to the implemented safeguard and the test that proves it.

**Done when:** `make test` includes a security test suite that passes, and `docs/security.md` covers all eight threat categories from the spec.

---

## Phase 13: Documentation and delivery of the working platform

**Goal:** The "workflow" half of the project is complete and submittable.

**Tasks**
- [ ] Final `README.md` (required deliverable, Markdown): overview, architecture diagram, setup, how to run, usage walkthrough with screenshots, security model, limitations, roadmap for the AI part.
- [ ] Clean repo: remove dead code, unused dependencies, and stray files; ensure `.env.example` is complete.
- [ ] One-command start (`make up`) verified on a clean machine/clone.
- [ ] Demo script: a documented run on the sample project and on one real repo.
- [ ] Tag the release: `v0.1-workflow-complete`.

**Done when:** a teammate can clone the repo, follow the README, and reproduce a full run without help.

---

# PART 2: The AI work (start ONLY after Phase 13 is tagged)

Copilot: do not touch any of this until the user explicitly says Part 2 has started.

## Phase 14: SLM benchmarking

- [ ] Choose benchmark tasks and datasets: code generation, completion, bug detection, explanation, refactoring, test generation.
- [ ] Build the benchmark runner in `evaluation/benchmarks/` using the existing `models/serving` client.
- [ ] Implement metrics in `evaluation/metrics/`: pass@k, unit-test pass rate, coverage, bug-detection precision/recall/F1, compile/execution success, hallucination/error rate, latency, TTFT, tokens/s, memory, tokens per task, cost per task.
- [ ] Compare Qwen, Phi, and at least one other SLM. Store results reproducibly (fixed seeds, config files, versioned outputs).

## Phase 15: Fine-tuning

- [ ] Build or select datasets per agent task in `research/finetuning/` (clean, deduplicate, split, remove secrets).
- [ ] Fine-tune with Unsloth + LoRA/QLoRA; save adapters and metadata in `models/adapters/`.
- [ ] Serve adapters through Ollama/serving config; make them selectable per agent.
- [ ] Compare base vs fine-tuned on the benchmark.

## Phase 16: Quantization and performance optimization

- [ ] In `research/quantization/`: FP16 vs INT8 vs INT4 variants, measure memory, latency, throughput, quality.
- [ ] KV cache, batching, efficient attention settings, context compression, prompt optimization, token reduction.
- [ ] Full vs reduced context experiments.

## Phase 17: Agentic evaluation and ablations

- [ ] Single-agent vs multi-agent comparison on the same tasks.
- [ ] All five ablations from the spec (base vs fine-tuned, FP16 vs INT8/INT4, standard vs optimized prompting, full vs reduced context, single vs multi-agent).
- [ ] LLMOps dashboards extended with evaluation results.

## Phase 18: Final report

- [ ] Extend `README.md` with methodology, results tables, charts, ablation analysis, security evaluation, limitations, and conclusion.
- [ ] Final cleanup, reproducibility check, final tag `v1.0`.

---

## Changelog

Add one line per completed phase: date, phase, short note.

- 2026-11-18, Phase 6, Docker sandbox and test-generation agent completed.
- 2026-12-14, Phase 5/6 audit, live validation still pending; approvals API, audit persistence, sandbox config and Redis host port added.
- 2026-12-14, Phase 7/7b, Review, Debug, DevOps, and Documentation agents completed and verified standalone.
- 2026-12-14, Phase 8, orchestrator graph, final report (JSON + Markdown), run cancellation, and approval pause/resume completed and verified live with Qwen.
- 2026-12-14, Phase 9, React/TypeScript dashboard (login, projects, live run detail over WebSocket, report, approvals, audit), OpenAPI-generated typed client, `GET /runs` history, and frontend Docker service completed and verified live.
- 2026-12-19, Figma mock frontend integrated on `feat/mock-frontend-integration` (old dashboard kept as `frontend-legacy/`): hybrid real/mock data via report adapters, real login/projects/runs/approvals wiring, new `GET /runs/{id}/trace` endpoint; Models/Evaluation/Settings data intentionally left as mock untouched.