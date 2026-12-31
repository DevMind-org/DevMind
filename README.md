# Efficient SLMs for Intelligent Software Engineering, Testing, and DevOps

## Quick start on Linux or WSL

Clone the repository and open its root. Use a separate Linux checkout in WSL to avoid mixing Windows and Linux virtual environments. Install Python 3.11–3.13 with `venv`, Node.js 22.12+ or 24 and npm. Select a Python executable with `PYTHON=python3.12` if needed.

### Adapter Lab demo without a GPU

```bash
bash scripts/setup.sh --lab-only --mock
MOCK_SLM=1 .venv/bin/python -m backend.demo
```

Open [Adapter Lab](http://127.0.0.1:5174/adapter-lab). This mode needs no LoRA weights, PyTorch, Docker or Ollama. It runs the actual UI, project store and orchestration with simulated model responses.

### Main dashboard and Adapter Lab

Install Docker with Compose v2 and the Ollama CLI. Start the Docker daemon and free host ports 5432 and 6379 for PostgreSQL and Redis. The main platform runs its own Ollama models even when Adapter Lab uses mock inference.

```bash
bash scripts/setup.sh --mock
```

The script creates the virtual environment, installs the Python and frontend dependencies, builds the sandbox and Semgrep MCP images, starts PostgreSQL and Redis, starts Ollama if needed and pulls missing `qwen2.5-coder:7b` and `phi4-mini:latest` models. Allow several GB for these downloads. It generates local credentials and host URLs in a new `.env` and the selected lab mode in `slm_server/.env`. Existing files are preserved. If you already have a Compose environment, check that the host API can reach the database, Redis and Ollama at the URLs in your file.

Run each of the following commands in its own terminal from the repository root.

```bash
.venv/bin/python -m uvicorn backend.app.main:app --port 8000
npm run dev --prefix frontend -- --host localhost --strictPort
MOCK_SLM=1 .venv/bin/python -m backend.demo
```

Open [the dashboard](http://localhost:5173), register, connect a project and choose **AI Agents**. Run **Code Analysis**, then select **Test Generation**. Pick the completed analysis by ID, choose **Use latest available**, or leave the previous output unused. Only the agent you launch will run. The platform records the selected source IDs in the report. The lab and dashboard maintain separate project histories.

In **Test Generation**, check the report as well as the run status. A completed run can contain failing tests. The agent checks Python syntax before running pytest in Docker and allows one correction for unusable output. If the model still fails, the report marks the fallback import check as partial. That check only verifies that the module imports.

If Ollama reports a CUDA kernel error, you can run the dashboard with CPU inference in two separate Linux terminals. The Ollama instance must have the dashboard models installed. Adapter Lab keeps its own GPU setting.

```bash
# Terminal 1
CUDA_VISIBLE_DEVICES=-1 OLLAMA_HOST=127.0.0.1:11435 ollama serve
# Terminal 2, in place of the usual backend command
OLLAMA_BASE_URL=http://127.0.0.1:11435 OLLAMA_TIMEOUT_SECONDS=240 .venv/bin/python -m uvicorn backend.app.main:app --port 8000
```

Use `bash scripts/setup.sh --check --mock` to check prerequisites without installing or launching anything. Omit `--mock` for automatic NVIDIA detection. If you want the CPU demo on a GPU-equipped laptop, keep `--mock` to skip all GPU requirements.

### Adapter Lab with CUDA

Use a Linux or WSL NVIDIA environment with a working `nvidia-smi`, a compatible PyTorch build and `hadolint` on the PATH. The script installs GPU dependencies, checks CUDA, verifies all ten adapters and then configures the lab. Supply either the local ZIP archives below or an HTTPS ZIP via `ADAPTERS_ARCHIVE_URL`. No public weights URL is bundled. Skip the archive arguments if the files are already installed.

```bash
bash scripts/setup.sh --gpu --lab-only \
  --archive /path/adapters_v1.zip --archive '/path/results(1).zip' \
  --archive /path/slm_missing_for_devmind.zip --archive /path/devops_v1.zip
.venv/bin/python scripts/fetch_adapters.py --verify
MOCK_SLM=0 .venv/bin/python -m backend.demo
```

Omit `--lab-only` to set up the dashboard too. For the CUDA 11.8 configuration tested on Python 3.12, set `TORCH_INDEX_URL=https://download.pytorch.org/whl/cu118` and `TORCH_VERSION=2.7.1+cu118` before setup. The base model and CPU prompt guard are downloaded separately on first use. Run the model server with a single worker.

For a shared private Hugging Face repository, package each pair as `adapters/<name>/adapter_config.json` and `adapters/<name>/adapter_model.safetensors` in one ZIP and set `ADAPTERS_ARCHIVE_URL` to its direct HTTPS download URL. Provide a read-only `HF_TOKEN` through the environment if required. Only requests to `huggingface.co` receive the token. Keep credentials and weights out of Git.

`scripts/fetch_adapters.py` uses the base model, LoRA rank, alpha and SHA-256 of each safetensors file from `handoff/models.yaml`. It ignores intermediate checkpoints, verifies a batch before installing it and never replaces existing weights. If an existing pair is incomplete or invalid, inspect it and move it aside before retrying. To keep weights elsewhere, export `SLM_MODEL_ROOT` in both the setup and launch terminals. It defaults to `models/`. You can also run the installer independently with `.venv/bin/python scripts/fetch_adapters.py archive1.zip archive2.zip` or use `--verify` for an offline check.

### Native Windows demo

With Python 3.11–3.13 and Node.js 22.12+ or 24, run the following in PowerShell from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm ci --prefix frontend
$env:MOCK_SLM = "1"
python -m backend.demo
```

### Try the lab

Open [the agent workspace](http://127.0.0.1:5174/adapter-lab). Save the prefilled FastAPI snippet, upload files, or import a small public GitHub repository as a project. Each project keeps its own source snapshot. Its first file is the focal file for prompts that operate on one file.

1. Choose **Code Analysis → Describe the repository architecture** and click **Run Code Analysis**.
2. Choose **Test Generation → Generate unit tests**. Under **Previous results to use**, select the Code Analysis run you just completed. Click **Run Test Generation**.
3. Open the new execution in **Run history**. Its inputs link to the exact result IDs sent to the agent. To run with source alone, clear the checkboxes. Each launch runs a single agent. Patch, fix and workflow proposals require approval before reuse.

The demo backend persists project snapshots, outputs, decisions and input IDs in `.devmind/lab.sqlite3`. The `LAB_DB` environment variable can override the location. Restarting keeps the history and marks interrupted runs as failed. One agent can run at a time per project. The model input guard also screens selected results. The local demo uses one backend worker. Its API and model server listen on ports 8010 and 8011, with Vite on 5174. Inference metrics go to `logs/inference.jsonl`. To run the adapter suite, set `MOCK_SLM=1` and run `python -m pytest -q slm_server/tests orchestrator/tests`.

The authenticated dashboard uses the main FastAPI backend and Ollama. The standalone demo uses its own model server and does not require a dashboard account.

### Model handoff

The manifest in `handoff/models.yaml` records the ten adapters, their prompts and weight hashes. The test stages use the training templates and generation limits in `handoff/test_prompts_t1_t4.json`. **Generate unit tests** (`t2`) uses the base model with LoRA disabled, strips a single Markdown fence and validates Python, Java or JavaScript syntax before returning code. The lab prompt menu also offers `t2_ft` (original adapter) and `t2_v4` (context-only) as experiments. Review uses the base model. See [the final Kaggle comparison](handoff/evals/test-generation.md).

For GPU inference, install a compatible CUDA PyTorch build and `slm_server/requirements-gpu.txt`, then set `MOCK_SLM=0`. Use one model server worker. The base loads once on GPU 0. Test generation uses greedy decoding and EOS IDs 151643 and 151645. T2 and T2 v4 use repetition penalty 1.08 by default. CPU input screening uses Meta Prompt Guard 2 with a Protect AI fallback.

The installer accepts the original archives from the team, including the `Livrable/devops-adapter-v1/adapter/` layout for Imane’s v1 model.

The demo backend exposes `POST /agents/devops` on port 8010. Send `{"task":"workflow","context":"Run pytest on push"}`. The response contains `ok`, `result`, `validation`, `attempts` and `error`. Workflow and diagnosis target Imane’s v1 adapter with the task-specific training prompts in the manifest. The lab checks workflow YAML structure or diagnosis JSON. For GPU mode, copy `adapter_config.json` and `adapter_model.safetensors` from `Livrable/devops-adapter-v1/adapter/` into `models/adapters/devops_v1/`. The r=32 v2 is an ablation. Dockerfile repair uses the base with LoRA disabled and validates the proposed text with `hadolint` on the backend PATH. The endpoint reports unavailable weights or tools explicitly. Model outputs are proposals. The full DevOps handoff is in `handoff/STATUS_devops_agent.md`.

## 1. Objective

The project aims to design and implement an AI-powered software engineering assistant based on Small Language Models (SLMs) such as **Qwen** and **Phi**, with a particular focus on:

- Parameter-efficient fine-tuning
- Low-resource inference
- Token optimization
- Software quality
- Automated testing and DevOps

The system will investigate how compact models can be specialized for software engineering tasks while reducing GPU memory consumption, inference latency, computational cost, and token usage compared with larger general-purpose LLMs.

## 2. Main Research and Development Components

- **SLM Benchmarking:** Compare Qwen, Phi, and other SLMs on software engineering tasks such as code generation, code completion, bug detection, code explanation, refactoring, and test generation.
- **Efficient Fine-Tuning:** Use **Unsloth** with **LoRA**/**QLoRA** and other Parameter-Efficient Fine-Tuning (PEFT) techniques to specialize SLMs for software engineering using limited computational resources.
- **Performance Optimization:** Investigate **quantization** *(storing numbers in smaller units)* (4/8-bit), KV cache, efficient attention, batching, context compression, prompt optimization, and token reduction, measuring latency, throughput, memory consumption, and cost.()
- **Software Quality:** Automatically analyze code quality, maintainability, complexity, vulnerabilities, coding standards, and technical debt, with integration into static-analysis tools.
- **Automated Testing:** Generate unit, integration, and API tests; analyze test coverage; generate regression tests; detect failing tests and propose fixes.
- **Agentic Software Engineering:** Implement specialized agents using **LangGraph**, such as:
    - Code Analysis
    - Test Generation
    - Debugging
    - Documentation
    - Code Review
    - DevOps agents
- **MCP Integration:** Use the **Model Context Protocol (MCP)** to provide controlled access to development tools, repositories, documentation, databases, issue trackers, testing frameworks, and DevOps infrastructure.
- **DevOps/CI-CD:** Integrate the AI assistant into Git/GitHub and CI/CD pipelines for automated code review, test execution, quality assessment, documentation, and deployment assistance.
- **LLMOps:** Monitor model versions, prompts, datasets, inference performance, token consumption, agent trajectories, and evaluation results.
- **React Web Application:** Develop a web-based interface using **React/TypeScript** with a **FastAPI** backend, allowing developers to interact with AI agents and visualize code-quality and DevOps results.

## 3. LLM Security

Security will be a dedicated component of the project. The project will investigate and mitigate:

- **Prompt Injection:** Direct and indirect prompt injection through source code, repositories, issues, and external documents.
- **Jailbreaking:** Attempts to bypass model safety restrictions and guardrails.
- **Data Leakage:** Unintended exposure of source code, credentials, API keys, and confidential project information.(exposing confidential data)
- **Malicious Code Generation:** Generation of unsafe code or dangerous shell commands.
- **MCP/Tool Security:** Excessive permissions and unauthorized tool execution.
- **Supply-Chain Attacks:** Repository poisoning and compromised third-party dependencies.
- **Insecure Output Handling:** Vulnerabilities present in generated code.
- **Excessive Agent Autonomy:** Uncontrolled action execution without human oversight.

> **Security Safeguards:** The system must enforce least-privilege access, sandboxed execution, tool allow-lists, input/output validation, secret filtering, human approval for sensitive operations, and complete audit logging.
> 

## 4. Experimental Evaluation

The project will establish a reproducible benchmark covering the full lifecycle:

`SLM` → `Fine-tuning` → `Quantization` → `Token Optimization` → `Agentic Workflow` → `Software Engineering Tasks`

### Metrics

| **Category** | **Evaluation Focus** |
| --- | --- |
| **Quality & Accuracy** | Code correctness, pass@k, unit-test pass rate, test coverage, bug-detection precision/recall/F1, code-quality metrics, vulnerability detection, compilation/execution success, hallucination/error rate |
| **Performance & Cost** | Inference latency, Time-to-First-Token (TTFT), tokens/second, GPU/CPU memory, input/output token counts, cost per task, energy consumption (where measurable) |

### Ablation Studies

Ablation studies will systematically compare:

1. **Base SLM** vs. **Fine-tuned SLM**
2. **FP16** vs. **INT8 / INT4**
3. **Standard** vs. **Optimized Prompting**
4. **Full** vs. **Reduced Context**
5. **Single-agent** vs. **Multi-agent**

## 5. Expected Deliverables & Project Constraints

### On-demand agents

Users choose one agent and one prompt per run. They can pass outputs from completed runs in the same project to another agent, including Code Analysis → Test Generation.


```
efficient-slm-se-assistant/
├── docker-compose.yml
├── models/
│   ├── serving/              # Ollama client and model configuration
│   └── adapters/             # LoRA/QLoRA artifacts and metadata
├── backend/
│   ├── app/                  # FastAPI routes, schemas, and auth
│   ├── agents/               # Specialized LangGraph agents
│   ├── mcp_servers/          # Domain-specific MCP tools
│   └── security/             # Guardrails, sandbox, and audit middleware
├── frontend/
├── research/
│   ├── finetuning/
│   └── quantization/
├── evaluation/
│   ├── benchmarks/           # Includes sample-project fixtures
│   ├── metrics/
│   └── llmops/
├── devops/
└── docs/
```

## Manual Compose setup

For the host API and local Docker tools, follow the quick start above. For a containerized API, copy `.env.example` to `.env` only if the file is absent. Use the Compose hostnames `postgres`, `redis` and `host.docker.internal` for this configuration. Set `POSTGRES_PASSWORD` and the password in `DATABASE_URL` to the same value and generate a fresh `JWT_SECRET` (for example, `openssl rand -hex 32`).

```bash
make up
curl http://localhost:8000/health
```

Open [the API docs](http://localhost:8000/docs). The Compose frontend at [localhost:5173/adapter-lab](http://localhost:5173/adapter-lab) proxies lab requests to its own mock lab service, which stores projects in the `lab_data` volume. Stop the services with `make down` to preserve database data.

### Running MCP-backed analysis

GitHub and SonarQube MCP servers are launched with the host Docker CLI. For
this workflow, run the backend on the host (do not mount the Docker socket into
the backend container) and use Compose only for PostgreSQL and Redis:

```bash
docker compose up -d postgres redis
```

Compose publishes PostgreSQL on `127.0.0.1:5432` and Redis on
`127.0.0.1:6379`, so the host backend can reach both services with `localhost`.
If `make up` already started the Compose backend, stop that service before
starting the host backend. Configure `GITHUB_TOKEN` with a read-only GitHub token,
`SONARQUBE_TOKEN` with a read-only SonarQube token, and
`SONARQUBE_PROJECT_KEY` with the key of an already-analyzed SonarQube project.
If the project key is unset, the workflow looks for `<owner>:<repo>`. No
SonarQube project is created and no scan is triggered by an analysis run.

Start the backend from the host with:

```bash
DATABASE_URL=postgresql+asyncpg://assistant:<password>@localhost:5432/assistant \
REDIS_URL=redis://localhost:6379/0 \
.venv/bin/uvicorn backend.app.main:app --reload
```

If GitHub credentials or a GitHub URL are unavailable, code analysis uses the
fixed local sample fixture and reports that fallback in its result. SonarQube
results are optional when no read-only token is configured. To run the live
MCP checks, start the services and set `RUN_MCP_INTEGRATION=1`,
`GITHUB_TOKEN`, `GITHUB_OWNER`, `GITHUB_REPO`, `SONARQUBE_TOKEN`, and
`SONARQUBE_PROJECT_KEY` as appropriate before running:

```bash
RUN_MCP_INTEGRATION=1 .venv/bin/python -m pytest \
  backend/mcp/github/test_github.py \
  backend/mcp/sonarqube/test_sonarqube.py -m integration
```

The GitHub and SonarQube checks each skip unless their required settings exist.

Run the backend tests with `make test`; they use an isolated SQLite database and
do not require running Docker services.

### Sandbox and approvals

Build the sandbox image once before running generated tests:

```bash
make sandbox-image
```

`SANDBOX_IMAGE`, `SANDBOX_TIMEOUT_S`, and `SANDBOX_MEM_MB` are read from the
environment. The recommended mode is to run the backend on the host, because
the backend container deliberately does not mount the Docker socket.

Sensitive actions (`github.push`, `github.create_pull_request`, `github.merge`,
and similar) are queued instead of executed. Authenticated users can inspect and
decide them with:

```bash
curl http://localhost:8000/approvals -H "Authorization: Bearer $TOKEN"
curl -X POST http://localhost:8000/approvals/<id>/approve -H "Authorization: Bearer $TOKEN"
curl -X POST http://localhost:8000/approvals/<id>/reject -H "Authorization: Bearer $TOKEN"
```

Approving a pending action resumes the paused run from its checkpoint;
rejecting it cancels the run. A run that hits a fatal step error still produces
a partial final report instead of failing silently.

### Individual runs, final reports and cancellation

Use `GET /runs/prompt-options` to list allowed prompts. To launch Test Generation with the latest analysis, send this body to `POST /runs` with the project's UUID and a bearer token.

```json
{
  "project_id": "<project UUID>",
  "target_agent": "test_generation",
  "prompt_option": "boundary",
  "input_handoffs": {"code_analysis": "latest"}
}
```

Use an exact run UUID instead of `latest` to select a specific output, or an empty `input_handoffs` object to work from project source alone. The API still supports a legacy full run when `target_agent` is omitted. Retrieve the report or request cancellation using the returned run ID.

```bash
curl http://localhost:8000/runs/$RUN_ID/report -H "Authorization: Bearer $TOKEN"
curl http://localhost:8000/runs/$RUN_ID/report.md -H "Authorization: Bearer $TOKEN"
curl -X POST http://localhost:8000/runs/$RUN_ID/cancel -H "Authorization: Bearer $TOKEN"
```

`/report` returns the `FinalReport` JSON (summary, findings, review, tests,
fixes, quality gate, DevOps, documentation, audit summary, and per-step token
counts/latency) and answers `409` while the run has not produced one yet.
Cancelling a run that already finished answers `409`. Step events
(`step_started`, `step_completed`, `step_failed`, `approval_required`,
`run_completed`, `run_cancelled`) are published on Redis channel
`run:{id}:events` and relayed to browsers over `WS /runs/{id}/events`
(token as bearer header or `access_token` query parameter).

### Dashboard

The dashboard covers login, registration, projects, agent selection, execution progress via WebSocket with polling fallback, reports and approvals. Its typed API client is generated from the backend OpenAPI schema (`npm run gen:api` in `frontend/`).

In development, test either configured Ollama model through the API:

```bash
curl -X POST http://localhost:8000/llm/test \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"Reply with a short greeting.","model":"qwen2.5-coder:7b"}'
```

Set `"model":"phi4-mini:latest"` to test Phi instead. This endpoint is disabled
when `APP_ENV` is not `development`; set `APP_ENV=production` before deploying.
After pulling both models locally, run the optional Ollama integration tests
from the host with `OLLAMA_BASE_URL=http://localhost:11434 pytest -m integration`.

### Running the code-analysis demo

Ollama runs on the Ubuntu host, not in Docker. Start or verify the host Ollama
service and make sure the configured models are available. Model names are
defined in `models/serving/model_config.py`; the current models are
`qwen2.5-coder:7b` and `phi4-mini:latest`.

```bash
python -m backend.agents.code_analysis.main
```

### Running the other agent demos

Each agent can run standalone on the fixed sample project. They use the same
Ollama client, security runtime, and typed result pattern:

```bash
python -m backend.agents.review.main
python -m backend.agents.test_generation.main
python -m backend.agents.debug.main
python -m backend.agents.devops.main
python -m backend.agents.documentation.main
```

The DevOps agent keeps proposed GitHub comments local for review. No comment is published automatically.
