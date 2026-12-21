# Related work

| Work | Decision and features | Target and evaluation |
|---|---|---|
| LLVM MLGO | Replaces individual LLVM heuristics. Its inlining study uses 11 numerical call-site, caller, callee and call-graph features. LLVM also documents learned register-allocation eviction. | Policy training optimizes inlining for size. The study compares with LLVM `-Oz` and tests generalization to real-world targets and later revisions. Deployment embeds models in LLVM. [MLGO paper](https://arxiv.org/html/2101.04808), [LLVM documentation](https://llvm.org/docs/MLGO.html). |
| MILEPOST GCC | Extracts static features and learns associations between program structure and beneficial combinations of GCC optimizations. | Uses iterative compilation measurements for time, size and compilation costs, with a collaborative optimization database. Evaluates selection on unseen programs after an offline search. [MILEPOST GCC paper, Sections 4–5](https://www.pure.ed.ac.uk/ws/files/7879040/ijpp.pdf). |
| CompTuner | Learns runtime from sampled combinations of compiler flags for a target program and uses particle swarm search to propose more combinations. | Tests per-program tuning for 20 cBench and PolyBench programs on GCC and LLVM. Compares with fixed O3 and other tuners under explicit time budgets. [CompTuner paper, Sections 2–4 and 6](https://arxiv.org/html/2304.14908). |
| OptiLearn | Selects one complete LLVM optimization level from three. Uses counts from the verified pre-optimization module and makes one prediction per candidate. | Trains on separate OptiLang program families and predicts median runtime. Compares O2, O3 and one-candidate random selection on held-out families, and measures selector overhead. [Experiment protocol](experiment-protocol.md). |

The implemented contribution is an end-to-end teaching and experiment tool for
measuring constrained pipeline selection, from a small custom frontend through
LLVM verification, safe selection and benchmark evaluation. Static features
and learned optimization choices are established approaches. The
[held-out results](held-out-results.md) support the measurement workflow and
expose selector cost on this small corpus.
