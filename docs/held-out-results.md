# Held-out evaluation

Compiler revision `bc7facb8741502c19485d2c59f9a6687665411d6`, LLVM 18.1.3, 11th Gen Intel(R) Core(TM) i5-11400H @ 2.70GHz, CPU affinity [0]. Runtime is the median of 15 timed workload calls in separate processes after 1 warm-up per program and mode.

The split contained 6 training, 2 validation, and 2 held-out families. The frozen Ridge model used alpha 10.0 and seed 2026. Model SHA-256 is `66bd5436d6656f01e26c7c98898fc46e30503ea606549973abe9b3d95f9ec7ab`.

All 8 program/mode pairs passed correctness and every measured ML invocation selected a candidate through the model.

| Program | ML choice | Fixed O2 ms | Fixed O3 ms | ML ms | ML IQR ms | O2/ML | O3/ML | Candidate regret |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| branch_sum | O2 | 2.983 | 2.974 | 2.988 | 0.189 | 0.998× | 0.996× | 0.29% |
| modular_power | O2 | 3.034 | 3.113 | 2.991 | 0.194 | 1.014× | 1.041× | 0.00% |

Geometric mean runtime speedup was **1.006× against O2** and **1.018× against O3**. Ratios below 1 indicate a slowdown. The true candidate effect may be smaller than run-to-run variation.

| Program | Fixed O2 compile + link ms | Fixed O3 compile + link ms | ML compile + link ms | ML selector ms | ML inference ms | O2/O3/ML bytes |
|---|---:|---:|---:|---:|---:|---:|
| branch_sum | 89.991 | 115.258 | 128.955 | 35.206 | 0.049 | 16328 / 16328 / 16328 |
| modular_power | 104.821 | 107.105 | 126.110 | 34.761 | 0.056 | 16328 / 16328 / 16328 |

The random policy sampled one pipeline per program and seed, matching the selector's one-candidate deployment budget. It uses the isolated measurements for that sampled candidate, including compilation and linking, and never picks the best of multiple runs.

| Program | Median O2/random speedup | Range O2/random | Median regret |
|---|---:|---:|---:|
| branch_sum | 1.000× | 0.994–1.003× | 0.29% |
| modular_power | 0.975× | 0.963–1.000× | 2.62% |

Regret uses the contemporaneous fixed-pipeline candidate medians. The separate ML execution timings reflect additional run-to-run noise even when its pipeline matches a baseline. Two held-out families are too few for a meaningful family-level confidence interval. Random seeds are policy draws on those same families. The report supports reproducing the selection and measuring its costs on this corpus and host.

Raw collection SHA-256 `09e818ecfa6f3f09765eea7f9d3ab6fe10fddb6bb20cd58c49a7f99242249344`. Evaluation artifact SHA-256 `ac818396e8be400dc2e0b3bce477457c8069ebda0a78fa135e8e604d9f7f5f3e`. See the [reproduction commands](experiment-protocol.md).
