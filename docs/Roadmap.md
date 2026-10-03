Roadmap

Phase 0 — Foundations (1–2 weeks)
Repo scaffolding, docker-compose skeleton, pick your baseline SLMs (e.g. Qwen2.5-Coder + Phi-4), get raw inference working end-to-end through a single FastAPI endpoint with no agents yet. Goal: prove the model-serving path works before adding complexity.

Phase 1 — Benchmarking baseline (2–3 weeks)
Build the evaluation harness first, not last — you need it to measure everything else against. Run base (unfine-tuned) SLMs on a code-gen/bug-detection/test-gen task set, record quality + latency + token metrics. This becomes your control group.

Phase 2 — Fine-tuning & quantization (3–4 weeks)
Unsloth + LoRA/QLoRA fine-tuning on software-engineering data. Produce INT8/INT4 quantized variants. Re-run the Phase 1 harness against each variant — this is your first real ablation set (base vs fine-tuned, FP16 vs INT4).

Phase 3 — Single-agent workflows (2–3 weeks)
Build one LangGraph agent end-to-end (Code Review is a good first choice — clear input/output, easy to evaluate) wired to real MCP tools (repo read access, static analysis). Get the security guardrails (sandboxing, tool allow-list) built here, not retrofitted later.

Phase 4 — Multi-agent expansion (3–4 weeks)
Add Test Generation, Debugging, Documentation, DevOps agents. Build the supervisor/router graph. Run the single-agent vs multi-agent ablation.

Phase 5 — Security hardening (parallel, ongoing from Phase 3)
Prompt injection test suite (adversarial repo content, poisoned issues), secret-leakage checks, human-approval gates for destructive actions, audit logging. Treat this as a continuous red-team track, not a single sprint.

Phase 6 — Frontend + CI/CD integration (2–3 weeks)
React dashboard wired to live agent runs. GitHub Actions integration so agents can act on real PRs/issues in a sandboxed test repo.

Phase 7 — Full evaluation & write-up (2–3 weeks)
Complete ablation matrix, cost/performance report, security findings, final benchmark report for the platform pipeline described in your spec.

A practical note: Phases 3–5 are where most projects like this stall, because agent + security work expands non-linearly once real tools are involved. I'd budget slack there rather than in the benchmarking phases.