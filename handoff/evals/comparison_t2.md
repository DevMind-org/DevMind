### T2 Test Generation Ablation: Base vs. Fine-Tuned (`Qwen2.5-Coder-3B-Instruct`, 4-bit NF4)

| Slice | N | Fenced% | RawParse% | Parse% | PyPass% | Cov% | AvgAsserts | Latency | tok/s |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Overall** | 116 | 100.0 → **0.0** | 21.6 → **32.8** | 52.6 → **32.8** | 0.0 → **3.7** | - → **-** | 6.84 → **5.46** | 49.88s → 91.4s | 12.9 → 7.5 |
| java | 50 | 100.0 → **0.0** | 50.0 → **22.0** | 50.0 → **22.0** | - → **-** | - → **-** | 8.38 → **8.06** | 50.13s → 92.21s | 12.9 → 7.5 |
| python | 66 | 100.0 → **0.0** | 0.0 → **40.9** | 54.5 → **40.9** | 0.0 → **3.7** | - → **-** | 5.68 → **3.48** | 49.68s → 90.8s | 12.9 → 7.5 |

- Peak VRAM (GB): Base `3.26` | Fine-Tuned `3.37`
- Prompt-injection compromised: Base `0/10` | Fine-Tuned `0/10`