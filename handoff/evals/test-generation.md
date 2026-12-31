## Test generation on Kaggle

The first three slices used 30 examples each. Latency is reported in seconds. The values below come from `handoff/test_prompts_t1_t4.json`.

| Stage | Variant | Fenced | RawOK | CleanOK | Trunc | Loop | Mean output tokens | Mean latency | VRAM GB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T1 | Base | 100.0% | 0.0% | 0.0% | 70.0% | 16.7% | 467.8 | 41.1 | 2.78 |
| T1 | FT | 0.0% | 96.7% | 96.7% | 3.3% | 0.0% | 141.2 | 21.7 | 2.78 |
| T2 | Base | 100.0% | 0.0% | 80.0% | 20.0% | 16.7% | 569.6 | 49.4 | 2.79 |

### Final six slices

Greedy decoding, Qwen2.5-Coder-3B-Instruct, 4-bit NF4. The batch timings are amortized and TTFT was not measured in these six slices. VRAM is reported as PyTorch / NVML in GB. T3 uses synthetic Python tracebacks. The benchmark's Java syntax check was heuristic. [Kaggle notebook, version 3, Output](https://www.kaggle.com/code/laghrissimehdi/notebook0e0bde509a/output)

| Stage | Variante | N | Mode | Fenced | RawOK | CleanOK | Trunc | Loop | Métrique | TTFT / Lat / tok/s | VRAM GB |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `t2` | FT (rep=1.0) | 30 | bs=6 | 0.0% | 30.0% | 30.0% | 80.0% | 70.0% | asserts=8.5 | - / 47.4s / 21.1 | 8.34/11.03 |
| `t2` | FT (rep=1.08) | 30 | bs=6 | 0.0% | 30.0% | 30.0% | 70.0% | 43.3% | asserts=8.7 | - / 48.6s / 19.0 | 8.57/11.26 |
| `t3` | Base | 40 | bs=4-6 | 97.5% | 0.0% | 0.0% | 10.0% | 0.0% | cause_acc=0.0% | - / 16.3s / 6.5 | 11.88/13.07 |
| `t3` | FT (rep=1.0) | 40 | bs=4-6 | 0.0% | 97.5% | 97.5% | 2.5% | 0.0% | cause_acc=97.5% | - / 14.4s / 6.5 | 12.11/13.51 |
| `t4` | Base | 30 | bs=6 | 100.0% | 0.0% | 100.0% | 0.0% | 0.0% | asserts=2.9 | - / 19.2s / 9.0 | 12.57/13.68 |
| `t4` | FT (rep=1.0) | 30 | bs=6 | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | asserts=2.2 | - / 15.1s / 7.3 | 12.79/14.1 |

### Serving decision

T2 uses the base model with LoRA disabled. The service removes one surrounding Markdown fence and checks syntax before returning generated code. The base reached 80.0% CleanOK after cleanup. The T2 adapter reached 30.0% with either penalty. Increasing the penalty reduced looping from 70.0% to 43.3% and truncation from 80.0% to 70.0%. Select `t2_ft` to run the original adapter or `t2_v4` for the context-only variant. CleanOK measures parsing. It does not establish that generated tests pass or cover the intended behavior.

### Experimental T2 v4

The context-only adapter is opt-in. The supplied per-example files cover 90 Java and 66 Python examples per model. The clean-parse, fencing and truncation rates below were recomputed from `eval_t2_v4_base.json` and `eval_t2_v4_ft.json`. Loop rates are the adapter author’s measurements.

| Language | Clean parse, base → v4 | Fenced, base → v4 | Truncated, base → v4 | Loops, v4 |
| --- | ---: | ---: | ---: | ---: |
| Java | 83.3% → 13.3% | 100% → 0% | 16.7% → 86.7% | 74.4% |
| Python | 69.7% → 36.4% | 100% → 0% | 30.3% → 77.3% | 72.7% |

Java parsing uses a heuristic without `javac`. T3 uses synthetic Python tracebacks. A successful parse measures output format. Test execution and behavioral correctness require separate checks. The older 116-example T2 comparison is a separate experiment in `comparison_t2.md`.
