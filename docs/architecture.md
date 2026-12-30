# Architecture

> **For Copilot:** This describes what the system is made of and how the parts talk to each other.
> Do not add components that are not listed here. If something seems missing, ask first.
> Current build order and status: `docs/roadmap.md`.

## 1. Diagram

```
                     ┌──────────────┐
                     │  DEVELOPER   │
                     └──────┬───────┘
                            │
                            ▼
                 ┌────────────────────┐
                 │ React + TypeScript │
                 └─────────┬──────────┘
                           │ REST/WebSocket
                           ▼
                 ┌────────────────────┐
                 │      FastAPI       │
                 │ API/Auth/Projects  │
                 └─────────┬──────────┘
                           │
          ┌────────────────┼─────────────────┐
          │                │                 │
          ▼                ▼                 ▼
     PostgreSQL          Redis          LangGraph
                                            │
                                            ▼
                                ┌────────────────────┐
                                │ Security / Policy  │
                                └─────────┬──────────┘
                                          │
                     ┌────────────────────┼──────────────────┐
                     │                    │                  │
                     ▼                    ▼                  ▼
                    MCP               SLM Model          Sandbox
                     │                 Server               │
          ┌──────────┼──────────┐       │                   │
          │          │          │       ▼                   ▼
          ▼          ▼          ▼     Qwen/Phi             Docker
       GitHub     SonarQube   Semgrep                        │
          │          │       (not planned yet)               ▼
          │          │          │                         Tests
          └──────────┴──────────┘                            │
                     │                                       │
                     └──────────────────┬────────────────────┘
                                        ▼
                                  LangGraph Agents
                                        │
                 ┌──────────────────────┼─────────────────────┐
                 │          │           │          │          │
                 ▼          ▼           ▼          ▼          ▼
               Code       Test       Debug      Review       DevOps
             Analysis   Generation   Agent       Agent        Agent
                 │          │           │          │           │
                 └──────────┴───────────┴──────────┴───────────┘
                                        │
                                        ▼
                                   Final Report
                                        │
                                        ▼
                                  React Dashboard
```

A sixth Documentation agent is added in Phase 7b.

## 2. Components

| Component | Responsibility | Talks to | Location | Status |
|---|---|---|---|---|
| React + TypeScript | Dashboard: start runs, live progress, reports, approvals, audit view | FastAPI (REST + WebSocket) | `frontend/` | Phase 9: working (login, projects/runs, live WebSocket progress, report, approvals, audit) |
| FastAPI | API, auth, projects, runs, approvals, audit | Postgres, Redis, LangGraph | `backend/app/` | Phases 1-4: health, auth, projects, runs, approvals |
| PostgreSQL | Users, projects, runs, agent steps, audit log, approvals | FastAPI, security layer | docker-compose | Phases 1-4: running |
| Redis | Run status cache, pub/sub for live events | FastAPI, orchestrator | docker-compose | Phase 1: running, host port published |
| LangGraph | Orchestrates the agent pipeline and shared run state | Agents, security layer | `backend/agents/` | Phases 3/6: Code Analysis and Test Generation graphs |
| Security / Policy | Allow-lists, secret filtering, guardrails, approval gate, audit log, sandbox control | Everything the agents touch | `backend/security/` | Phase 4: implemented, hardening in Phase 12 |
| MCP layer | Controlled access to external tools | GitHub, SonarQube | `backend/mcp/` | Phase 5: code-complete, live validation pending |
| SLM server (Ollama) | Serves Qwen/Phi | Called only via `models/serving/` client | `models/serving/` | Phase 2: working |
| Documentation agent | Produces README sections, docstring suggestions, and API notes | Only through the runtime wrappers | `backend/agents/documentation/` | Phase 7b: working standalone |
| Sandbox | Runs generated tests/code in isolated Docker containers | Security layer only | `backend/security/sandbox/`, `devops/sandbox/` | Phase 6: working, network isolation verified |
| Semgrep | Static analysis tool | via MCP (future) | n/a | **not planned yet** |
| Agents (6) | Code Analysis, Test Generation, Debug, Review, DevOps, Documentation | Only through the runtime wrappers | `backend/agents/` | Phases 3-7b: all six working standalone |
| Final Report | Aggregates all agent outputs into one typed report | Postgres, dashboard | `backend/agents/report/` | Phase 8: working (JSON + Markdown endpoints) |

Update the Status column as phases complete.

## 3. Key design rules

1. **One path for everything.** Agents never import the Ollama client, MCP client, Docker SDK, or filesystem helpers directly. They call `call_llm()` and `call_tool()` from `backend/agents/runtime.py`, which route through `backend/security/`.
2. **Security layer pipeline** for every call: policy check -> secret redaction -> input guardrail -> execute -> output guardrail -> audit log.
3. **Untrusted by default.** Repo files, issues, PR text, docs, MCP results, and model output are all untrusted data.
4. **Sandbox only.** Generated code and tests are executed only inside Docker sandbox containers, never on the host or in the backend container.
5. **Typed everywhere.** Agent inputs/outputs and API payloads are Pydantic models. Model text is parsed defensively and failures never crash a run.
6. **Human in the loop.** Sensitive actions create a pending approval and pause the run.
7. **Agents suggest, they do not apply.** Fixes and GitHub writes are proposals unless a human approves.

## 4. Request flow

1. Developer starts a run in the dashboard (repo URL + options).
2. FastAPI authenticates, creates an `AnalysisRun`, and starts the orchestrator graph in a background task.
3. The orchestrator runs the pipeline:

```
ingest_repo -> code_analysis -> review -> test_generation -> run_tests
      -> (failures?) debug [max 2 loops] -> quality_assessment -> devops -> documentation -> report
```

4. Each agent calls LLM/tools through the runtime wrappers -> security layer -> (SLM server | MCP | Sandbox).
5. Every step emits events to Redis (`run:{id}:events`); FastAPI relays them over WebSocket to the dashboard.
6. Sensitive actions pause the run until approved or rejected.
7. The report node builds the `FinalReport`, stored in Postgres and shown in the dashboard.

## 5. Agents

All agents follow the same structure:

```
backend/agents/<name>/
├── prompts.py     # PROMPT_VERSION + prompt templates (no inline prompts elsewhere)
├── nodes.py       # graph node functions
├── graph.py       # build_graph() -> compiled LangGraph
└── schemas.py     # typed input/output (Pydantic)
```

| Agent | Input | Output | Tools it may use |
|---|---|---|---|
| Code Analysis | files from repo, SonarQube metrics | `CodeAnalysisResult` (summary, findings, complexity) | GitHub read, SonarQube read |
| Review | code/diff, analysis, Sonar issues | `ReviewResult` (comments, verdict) | GitHub read, SonarQube read |
| Test Generation | target files, analysis | `TestRunResult` (tests, pass/fail, coverage) | GitHub read, sandbox |
| Debug | failing tests + code | `FixSuggestion[]` (patch text + explanation) | sandbox |
| DevOps | repo layout, run results | `DevOpsResult` (CI suggestions, readiness checklist, proposed PR comment) | GitHub read; GitHub write = approval required |
| Documentation | code, analysis, review | `DocumentationResult` | GitHub read |

Exact allow-lists live in `backend/security/policies.yaml` (deny by default).

### Shared run state (`backend/agents/state.py`)

```
RunState:
  run_id, project_id, repo_url
  files: list[FileRef]
  analysis: CodeAnalysisResult | None
  review: ReviewResult | None
  test_result: TestRunResult | None
  fixes: list[FixSuggestion]
  quality_gate: QualityGateResult | None
  devops: DevOpsResult | None
  documentation: DocumentationResult | None
  report: FinalReport | None
  debug_attempts: int
  errors: list[StepError]
```

## 6. Security layer (`backend/security/`)

| Module | Purpose |
|---|---|
| `policy.py` | Per-agent tool allow-lists, deny by default, marks tools as `requires_approval` |
| `secrets.py` | Detects and redacts secrets in prompts, tool args/results, logs, reports |
| `guardrails.py` | Input: wrap untrusted text, flag injection patterns. Output: block dangerous commands, validate schema |
| `approval.py` | Pending-approval store and gate for sensitive actions |
| `audit.py` | Append-only audit log (agent, action, redacted args, decision, status) |
| `sandbox.py` | Docker sandbox: no network, read-only FS, non-root, CPU/mem/pids limits, timeout |

## 7. MCP servers

| Server | Purpose | Mode | Status |
|---|---|---|---|
| GitHub | repo tree, file read, PRs, issues, diffs | read-only by default; writes need approval | container working |
| SonarQube | analysis issues, quality gate, metrics | read | container working (two Docker containers) |
| Semgrep | static analysis | n/a | not planned yet |

Custom MCP tools live in `backend/mcp/`. The MCP client manager is configured from env vars and reached only via `call_tool()`.

## 8. Data model (initial)

| Table | Main fields |
|---|---|
| `users` | id, email, password_hash, created_at |
| `projects` | id, owner_id, name, repo_url, created_at |
| `analysis_runs` | id, project_id, status, options (json), report (json), created_at, finished_at |
| `agent_steps` | id, run_id, agent, status, input_summary, output (json), model, prompt_version, prompt_tokens, completion_tokens, latency_ms, started_at, finished_at |
| `audit_logs` | id, run_id, agent, action, args_redacted (json), decision, status, created_at |
| `approvals` | id, run_id, action, payload (json), status, decided_by, decided_at |

## 9. API surface (initial)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| POST | `/auth/register`, `/auth/login` | auth |
| GET/POST | `/projects`, `/projects/{id}` | projects |
| POST | `/runs` | start a run |
| GET | `/runs/{id}` | status |
| GET | `/runs/{id}/report` | final report |
| GET | `/runs/{id}/trace` | agent trajectory |
| POST | `/runs/{id}/cancel` | cancel |
| WS | `/runs/{id}/events` | live progress |
| GET | `/approvals` | pending approvals |
| POST | `/approvals/{id}/approve` or `/reject` | decide |
| GET | `/audit` | audit log |
| POST | `/webhooks/github` | GitHub triggers (signature verified) |
| POST | `/llm/test` | dev-only prompt test |

## 10. WebSocket events

`step_started`, `step_completed`, `step_failed`, `approval_required`, `run_completed`, `run_failed`.
Payload: `{ run_id, step, status, timestamp, detail }`.

## 11. Environment variables (put all in `.env.example`)

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Postgres connection |
| `REDIS_URL` | Redis connection |
| `JWT_SECRET`, `JWT_EXPIRE_MINUTES` | auth |
| `OLLAMA_BASE_URL` | Ollama endpoint |
| `OLLAMA_TIMEOUT_SECONDS` | Ollama request timeout |
| `GITHUB_TOKEN` | least-privilege token for GitHub MCP |
| `GITHUB_WEBHOOK_SECRET` | webhook HMAC |
| `SONARQUBE_URL`, `SONARQUBE_TOKEN` | SonarQube MCP |
| `SANDBOX_IMAGE`, `SANDBOX_TIMEOUT_S`, `SANDBOX_MEM_MB` | sandbox limits |
| `FRONTEND_ORIGIN` | CORS |
| `APP_ENV` | application environment; `/llm/test` is available only in development |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | local PostgreSQL container credentials and database |

Never commit real values.

## 12. Repository layout

```
efficient-slm-se-assistant/
├── docker-compose.yml
├── Makefile
├── .env.example
├── .github/                  # copilot instructions, prompts, CI workflows
├── models/
│   ├── serving/              # Ollama client and model configuration
│   └── adapters/             # LoRA/QLoRA artifacts (Part 2)
├── backend/
│   ├── app/                  # FastAPI routes, schemas, auth, db
│   ├── agents/               # LangGraph agents, runtime wrappers, orchestrator
│   ├── mcp/          # MCP client and custom tools
│   ├── security/             # policy, secrets, guardrails, approval, audit, sandbox
│   └── tests/
├── frontend/
├── research/                 # Part 2 only
│   ├── finetuning/
│   └── quantization/
├── evaluation/
│   ├── benchmarks/           # sample-project fixture lives here now
│   ├── metrics/              # Part 2 only
│   └── llmops/               # Part 2 only
├── devops/                   # sandbox image, CI helpers
└── docs/
```

Model definitions are kept in `models/serving/model_config.py`.

## 13. Explicitly out of scope right now

Benchmarking, metrics, ablations, fine-tuning, quantization, Semgrep, token-optimization research. See the roadmap, Part 2.