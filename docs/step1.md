Per-agent recommendations (once phase 1 works)

| Agent | First model to try | Why |
| --- | --- | --- |
| Code generation | Qwen2.5-Coder-7B-Instruct | Already your baseline |
| Testing | Qwen2.5-Coder-7B or a LoRA on top of it | Verified LoRA gains large in Go-UT-Bench study |
| Debugging/repair | Qwen2.5-Coder-7B or 14B | Repair needs more reasoning; 14B if VRAM allows |
| Code review | Qwen2.5-Coder-7B | No strong fine-tune found yet; base model is fine to start |
| Security | Qwen2.5-Coder-7B, later fine-tune on PrimeVul | Vulnerability detection benefits heavily from fine-tuning — base model will be weak here |
| DevOps | Qwen2.5-Coder-7B or Qwen3.5-4B | Neither is DevOps-specialized; this is your weakest-covered agent, expect to need your own data |
| Documentation | Qwen2.5-Coder-3B or even 0.5B | This task doesn't need a big model — good place to save compute |

Practical tip: use the same base model family (Qwen2.5-Coder) across agents at first, just different sizes/prompts. That keeps your LangGraph orchestration simple — one tokenizer format, one chat template, one set of quirks to debug — before you introduce multiple model families.

Quick sanity checklist before you move to research phase
 Model responds via API endpoint your LangGraph code can call
 Basic code-gen prompt works
 Basic test-gen prompt works
 MCP tool-calling works with this model (function calling support — Qwen2.5-Coder supports it, verify the exact template)
 You can measure tokens/sec and VRAM on your actual hardware

Once that loop is solid, come back and I'll help pick/download specialized fine-tunes or set up your first LoRA run