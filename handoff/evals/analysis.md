Reported by the adapter author in section 6 of `model_handoff_guide_non_dl_friendly.md`. The following figures are from that handoff.

Tested on **Kaggle T4 (4-bit NF4)** using held-out test examples and **strict raw JSON parsing** (no post-processing or Markdown fence stripping):

| Stage | Test Examples (`n`) | Base Model Raw JSON | Base Model Markdown-Wrapped | Our Fine-Tuned Raw JSON | Schema OK | Avg Speed (T4, unbatched) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Stage 2** (Deps/Dead Code) | 14 | 0.0% | 100.0% | **100.0%** | **100.0%** | 13.43 s / call |
| **Stage 3** (Security + Diff) | 30* | 0.0% | 100.0% | **93.3%** | **93.3%** | 38.45 s / call |
| **Stage 4** (OpenAPI) | 30* | 13.3% | 86.7% | **100.0%** | **100.0%** | 11.90 s / call |

* **Stage 1 smoke test:** Valid raw JSON in **11.92 s**.
* **Takeaway for the team:** Out of the box, the base model wraps almost everything in Markdown (```` ```json ... ``` ````), which breaks automated parsers. Our fine-tuning eliminates that formatting chatter (**0% fenced**) and produces clean, schema-compliant JSON directly.
* **Known Limitations (be honest in the final report):**
  * `*` Partial sample evaluated so far (`stage3` has 260 test rows total; `stage4` has 98).
  * `stage2` has only 140 training / 14 test examples (proof-of-concept size).
  * `stage3` metric checks hunk format (`@@ `), not whether every patch applies cleanly and resolves the CVE.
  * Speeds above are unoptimized PyTorch 4-bit inference; vLLM will be significantly faster.
