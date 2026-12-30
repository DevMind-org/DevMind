# Status: Fine-tuned DevOps agent (SLM project)

**Integration update, 2026-12-29.** Imane delivered both adapters and the task-specific prompts in `Livrable.zip`. The lab serves v1 (rank 16, alpha 16) for workflow and diagnosis. The rank-32 v2 is experimental. The updated diagnosis baseline with the twelve labels reached 0.28 micro-F1, compared with 0.40 for the frequency baseline and 0.54 for v1. The dated training notes below describe the earlier handoff. For installation and routing see the [lab README](../README.md#model-handoff).

- **Project:** Efficient SLMs for Intelligent Software Engineering, Testing and DevOps
- **Part covered here:** dataset, QLoRA fine-tuning, evaluation, LangGraph DevOps agent
- **Branch used:** `feat/devops-dataset` (benchmarking / fine-tuning work was on `feat/benchmarking-FT`)
- **Last update:** 2026-12-20 | **Project deadline:** 2027-01-01
- Items marked **TODO(Imane)** are things I have not confirmed or recorded yet.

---

## 1. TL;DR

- A QLoRA adapter on **Qwen2.5-Coder-3B-Instruct (4-bit)** was trained on 3 CI/CD tasks. On the held-out test split it clearly beats the base model on **workflow generation (T1)** and **CI-failure diagnosis (T3)**. It shows **no measured benefit on Dockerfile repair (T2)**.
- The **agent code exists and its unit tests pass**, but it has **not been run end-to-end with the real model**: no model server is running yet.
- Missing for a full demo: a served model (GGUF + local server), the FastAPI route connected to the app, and the final evaluation of the served model.

---

## 2. What is done (with evidence)

### 2.1 Benchmark (Groups 1 and 2)
- 4 models benchmarked and the 3B model quantized, all scored, with a quality / memory / speed trade-off and quantization summaries. (Details live in the earlier benchmark results in the repo.)

### 2.2 Dataset (frozen for run v1)

| Task | Input -> Output | Source | Check | Examples (train / val / test) |
|---|---|---|---|---|
| T1 workflow generation | requirements spec -> GitHub Actions YAML | real workflows from permissively licensed GitHub repos (MIT / Apache-2.0 / BSD-3) | `actionlint` must pass | 450 (384 / 34 / 32) |
| T2 Dockerfile fix | Dockerfile + hadolint findings -> corrected Dockerfile | real Dockerfiles with **synthetic injected defects** (original = target) | `hadolint` | 105 (90 / 7 / 8) |
| T3 CI failure diagnosis | failed-job log excerpt -> JSON `failure_types` (12 labels) | CI-Repair-Bench (565 rows, license **not declared**, so do not redistribute the raw data) | label match | 565 (385 / 111 / 69) |

- Merged files: `train.jsonl` = 859 examples, `val.jsonl` = 152, `test.jsonl` = 109. Chat-format JSONL.
- **Splits are by repository** (hash of repo name), so forks and files of one project never straddle train and test.
- Filters on T1: dedup, length cap, basic secret regex, max 2 files per repo, strict `actionlint` pass.
- Max measured sequence length: 1,988 tokens (nothing above 2,048).
- Validators: `actionlint` 1.7.12, `hadolint` 2.16.1, wrapped in `research/dataset/validate/validators.py`.
- `data/` is **not committed** (raw data keeps its original licenses). Only scripts are in Git.

### 2.3 Training run v1 (Kaggle T4)
- Unsloth + QLoRA, r=16, alpha=16, lr 2e-4, 2 epochs, max_seq_len 2048, responses-only loss, packing **on** (859 docs -> 285 packed rows), 114 steps, about 19.5 min. 0.96% of parameters trained.
- Loss: train 0.762 -> 0.627, validation 0.607 -> 0.598 (no sign of overfitting).

### 2.4 Evaluation of v1 on the frozen test split (greedy decoding)

| Task | Metric | Base (4-bit) | Fine-tuned | Reading |
|---|---|---|---|---|
| T1 (n=32) | actionlint pass rate | 1/32 (0.03) | 26/32 (0.81) | large gain |
| T2 (n=8) | improved / back to original level | 8/8 / 8/8 | 7/8 / 6/8 | inconclusive, not a gain |
| T3 (n=69) | micro-F1 | 0.00 | 0.54 (4/69 exact match) | see caveat below |

### 2.5 DevOps agent (LangGraph), `src/devops_agent/agent.py`
- Tasks: `workflow`, `dockerfile`, `diagnose`.
- Graph: prepare -> generate -> validate -> (repair, max 3 attempts) -> end.
- Tools are the fixed `actionlint` / `hadolint` calls only (allow-list).
- Security controls: refuses inputs containing secrets, input size cap, unknown tasks rejected, secrets redacted in outputs, output validation (YAML lint / Dockerfile lint / JSON labels), audit log in `logs/devops_agent_audit.jsonl`.
- Dockerfile task never returns something worse than the input.
- **Tests:** `PYTHONPATH=src pytest -q tests/` -> **4 passed** (repair loop, secret refusal, unknown or oversized input, secret not leaked in output). These use a **fake LLM**, so they prove the plumbing only.
- Planned API (not yet wired): `POST /agents/devops` with `{"task": "workflow|dockerfile|diagnose", "context": "<text>"}` -> `{ok, result, validation, attempts, error}`.

---

## 3. Limitations (to state honestly in the report)

1. **T2 uses synthetic defects** (5 rule-based mutations). It tests rule-following, not real repair ability. Test set is only 8 examples.
2. **T1 prompts are derived from the answer** (spec parsed from the target YAML). CI boilerplate also overlaps across repos. Passing `actionlint` does not prove the workflow matches the spec.
3. **T3 baseline is not fair:** the v1 prompt did not list the 12 allowed labels, so the base model invented label names (hence F1 = 0.00). Fair baseline = base model with the label list in the prompt. Labels are LLM-annotated multi-label, and a "predict the 2 most common labels" baseline has not been computed yet.
4. **Small test sets** (32 / 8 / 69), one run, one seed, greedy decoding. Do not over-claim differences.
5. Numbers were measured on the adapter in 4-bit on Kaggle, **not on the GGUF file** the agent will serve. Quantization may change quality.
6. Scope: 3 CI/CD tasks only. No Kubernetes / Terraform.

---

## 4. In progress / not done

| Item | Status |
|---|---|
| Run v2 (packing off, 3 epochs, best checkpoint by val loss, T3 prompt with label list) | notebook has the v2 settings but its dataset paths point to the original datasets. **TODO(Imane): confirm which datasets were used and record the epoch table and scores** |
| Real Dockerfile fix pairs from git history (replace synthetic T2) | script written (`research/dataset/collect/collect_dockerfile_fixes.py`). **TODO(Imane): run on 50 repos, report yield, read 10 pairs** |
| Export adapter to GGUF + serve with llama.cpp (`llama-server`, port 8080) | **not done**. Agent currently fails with connection refused (expected) |
| `research/eval/run_agent_eval.py` (agent on T1 test specs: first-attempt pass vs after repair) | written, **cannot run until a model is served** |
| FastAPI route + React UI integration | **TODO(Imane/teammate): see questions in section 6** |
| README report sections, 5-min demo | not started |

---

## 5. How to reproduce

```bash
# environment: Python venv at repo root, actionlint + hadolint in ~/.local/bin
export GH_TOKEN=...            # set via `read -rs GH_TOKEN`; never commit or paste it

# dataset (T1, T2, T3 -> merged)
python research/dataset/collect/collect_workflows.py 2
python research/dataset/collect/collect_dockerfiles.py
python research/dataset/build/build_t1.py
python research/dataset/build/build_t2.py
python research/dataset/build/build_t3.py
python research/dataset/build/merge_dataset.py
python research/dataset/audit/token_stats.py

# training + prediction: Kaggle notebook (T4), datasets devops-slm-dataset / devops-slm-test
# scoring on the predictions
python research/eval/score_devops.py results/v1/pred_base.jsonl results/v1/pred_finetuned.jsonl

# agent tests (no model needed)
pip install langgraph requests pytest
PYTHONPATH=src pytest -q tests/
```

Key paths:

```
research/dataset/{collect,validate,build,audit}/   dataset pipeline and validators
research/eval/                                      scoring and agent evaluation
src/devops_agent/agent.py                           LangGraph agent
tests/test_devops_agent.py                          agent tests
results/v1/                                         predictions (base + fine-tuned)
logs/devops_agent_audit.jsonl                       agent audit log
```

---

## 6. Questions / what I need from the team

1. What does the **FastAPI app** look like (folder layout, one existing route)? I will add the router `POST /agents/devops` there.
2. Who runs the **model server** for the demo? A laptop CPU with a GGUF + llama.cpp, or a GPU notebook behind a tunnel?
3. Is the **React page** expected to show the validation report (lint findings, number of attempts)? The agent returns them.
4. Do we want the **security test table** (secret refusal, input limits, output redaction) in the final README? The tests already exist.

## 7. Rules for everyone
- Never commit or paste tokens. Use environment variables or Kaggle secrets.
- Never train on `test.jsonl`. Choose settings with validation loss only; report v1 and v2 as separate rows.
- Keep raw datasets out of Git (license), commit scripts and results.

## 8. Plan to the deadline (2027-01-01)
1. Record v2 results (or keep v1) using a fixed rule: use v2 only if val loss and the T1 / T3 test scores are at least as good as v1.
2. Export GGUF, serve it, run the agent on 5 real examples per task, and measure latency.
3. Connect the FastAPI route and the React UI.
4. Write the README (method, results table, limitations, security tests) and record the 5-minute demo.
