Architecture: Layered View

 7 layers, each with a clear contract to the ones above/below it. This keeps research code (fine-tuning, quantization) decoupled from the product code (agents, API, UI) — a common failure mode in ML-heavy projects is letting notebook code leak into production paths.

1. Model Layer — owns the SLMs themselves

Base model loading/serving (Qwen, Phi via vLLM or Ollama)
Fine-tuned adapter registry (LoRA/QLoRA weights, versioned)
Quantized variants (INT8/INT4 exports)
Exposes a single internal inference interface (e.g. OpenAI-compatible endpoint) so nothing upstream cares whether it's talking to base-Qwen-FP16 or fine-tuned-Phi-INT4

2. Agent Layer — the reasoning/orchestration logic

LangGraph graphs, one per specialized agent (Code Analysis, Test Generation, Debugging, Documentation, Code Review, DevOps)
A supervisor/router graph that decides which agent(s) handle a request
Agents only ever call the Model Layer and the MCP Layer — never touch infra directly

3. MCP / Tool Layer — controlled access to the outside world

MCP servers wrapping: repo access, static analysis tools, test runners, issue trackers, CI/CD triggers
This is also where your security enforcement physically lives: allow-listed tools, scoped credentials, sandboxed execution (containers/gVisor for anything that runs generated code)

4. Security & Guardrails — cross-cutting, not a "phase" you finish

Input/output filtering (prompt injection detection, secret scanning)
Human-approval gates for sensitive tool calls (deploys, force-pushes, destructive ops)
Audit log sink (immutable, append-only)
Sits as middleware in front of both the Agent Layer and MCP Layer, not bolted on after

5. Backend API Layer — FastAPI

REST/WebSocket endpoints for the frontend
Session/state management for agent runs (streaming intermediate steps to UI)
Auth, rate limiting, request validation

6. Frontend — React/TypeScript

Agent run visualizer (trace of what each agent did, tool calls made)
Code-quality and test-coverage dashboards
Human-in-the-loop approval UI for gated actions

7. Evaluation & LLMOps — the layer that makes your research claims defensible

Benchmark harness (runs the same task set across base vs fine-tuned vs quantized variants)
Metrics store (latency, tokens, pass@k, cost) — Langfuse or similar
Prompt/dataset/model versioning so every experiment is reproducible