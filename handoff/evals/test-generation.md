## Test generation on Kaggle

The handoff reports greedy 4-bit decoding on 30 examples per slice. The parallel T1–T4 evaluation and T2 repetition-penalty ablation are pending. The three partial slices are recorded in `test_prompts_t1_t4.json`.

| Slice | Raw OK | Clean OK | Fenced | Mean latency |
| --- | ---: | ---: | ---: | ---: |
| T1 base | 0.0% | 0.0% | 100.0% | 41.1 s |
| T1 adapter | 96.7% | 96.7% | 0.0% | 21.7 s |
| T2 base | 0.0% | 80.0% | 100.0% | 49.4 s |

### Experimental T2 v4

The context-only adapter is opt-in. The supplied per-example files cover 90 Java and 66 Python examples per model. The clean-parse, fencing and truncation rates below were recomputed from `eval_t2_v4_base.json` and `eval_t2_v4_ft.json`. Loop rates are the adapter author’s measurements.

| Language | Clean parse, base → v4 | Fenced, base → v4 | Truncated, base → v4 | Loops, v4 |
| --- | ---: | ---: | ---: | ---: |
| Java | 83.3% → 13.3% | 100% → 0% | 16.7% → 86.7% | 74.4% |
| Python | 69.7% → 36.4% | 100% → 0% | 30.3% → 77.3% | 72.7% |

Java parsing uses a heuristic without `javac`. T3 uses synthetic Python tracebacks. A successful parse measures output format. Test execution and behavioral correctness require separate checks. The older 116-example T2 comparison is a separate experiment in `comparison_t2.md`.
