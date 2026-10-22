# Twelve-week development roadmap

Sections 13–15 of [the specification](project-spec.md) are authoritative. The
40-task [transfer manifest](backlog.json) preserves Section 14 titles, roles,
priorities, dependencies and milestones. Weeks below are delivery targets derived
from Section 13, not dates. The specification has no per-task Week column in its
actual tables, so this mapping is explicit for review. Early preparation (LLVM
smoke in Week 2, candidate validation Week 4, manifests Week 3) does not move the
final M2 tasks out of Weeks 7–10. T35 is ongoing with completion in Week 11. T39/T40
are optional Week 12 capacity only and never block the core path. Phase labels
P0–P8 in the schedule are distinct from issue priorities P0/P1/P2.

| Milestone | Window | Exit condition |
|---|---|---|
| M0 — Project Setup and Design | Week 1 | Reviewed scope/contracts, reproducible scaffold and documented environment blockers |
| M1 — Frontend and Baseline Compiler | Weeks 2–6 | Valid/invalid frontend tests, verified IR, three expected executable results |
| M2 — Optimization Selection and Dataset | Weeks 7–10 | Valid candidates/features, correct reproducible dataset, versioned ML path with safe fallback |
| M3 — Evaluation and Final Deliverables | Weeks 11–12 | Held-out baselines, honest metrics/report, clean-clone demo and reviewed release |

| Week / phase | Person A | Person B | Deliverable and acceptance / integration checkpoint |
|---|---|---|---|
| 1 / P0 | Scope, language draft, AST/location/diagnostic contracts | Toolchain, CMake, CI, Python setup, board | Review scope and contracts together; clone/build/test works or blockers have concrete resolutions |
| 2 / P1 | Lexer and token/location/error tests | LLVM API/verifier/optimization smoke, version documentation | Token cases pass, LLVM versions/pipelines verified, generated files remain under build/ |
| 3 / P1 | Parser and owned AST, precedence/errors | Draft benchmark manifests/metadata | Review AST adapter jointly; sum source parses; malformed syntax rejected with locations |
| 4 / P2 | Symbols/scopes, types, semantic errors | Validate candidates and draft feature/target definitions | Freeze v1 grammar together; invalid programs cannot reach IR |
| 5 / P3 | Functions/variables/arithmetic IR and lifetimes | Safe LLVM tool invocation and baseline output paths | Joint source-to-verified-IR test; T16 verifier rejects malformed modules |
| 6 / P3 | Control flow, terminators, executable correctness | Fixed baseline integration, correctness smoke runner | Three programs compile/run correctly including sum; no large collection before this gate |
| 7 / P4 | Integration fixes and construct regressions | Candidate allowlist, features and selector contract | Freeze feature and C++/Python schemas; candidates execute and fallback behavior is explicit |
| 8 / P5 | Diverse benchmark sources and expected behavior | Harness, warm-up/repeats, size/compile timings and metadata | Review corpus jointly; correctness gates measurements; deterministic manifests and structured records |
| 9 / P5 | Audit expected outputs, investigate failures | Collect actual data and validate quality | Freeze family splits, IDs, dataset version and seed together; raw/derived records distinguished |
| 10 / P6 | Driver ML flag, baseline independence, failure tests | Seeded model, inference validation, metadata | End-to-end selection/fallback passes; held-out test data unused for tuning |
| 11 / P7 | Full candidate correctness suite, contribution review | O2/O3/random/ML evaluation, generalization, metrics | Reproducible figures/tables and limitations; no invented gains or sample sizes |
| 12 / P8 | Correctness hardening, diagnostics, language/readme review | Repeat experiments, freeze versions/results | Joint final report/demo/presentation and clean-clone verification; release only after gates |

Critical path: scope/toolchain/build → language/contracts → lexer/parser/AST →
semantic checks → IR/verifier/driver → executable correctness → candidates/features
and corpus/harness → validated dataset → model/inference → integration → held-out
evaluation → report/demo/release. The model never blocks the fixed compiler path.

Every week: integrate small PRs, review each other's interfaces, run relevant
behavioral tests and CI, and record completed/blocked issues plus working evidence.
Review the board at least twice weekly; do not close milestones until gates pass.
Unconfirmed instructor requirements and usernames remain explicit blockers; draft
setup work is authorized but does not resolve them.

| Task | Accountable role | Priority | Area | Planned week | Milestone | Blocked by |
|---|---|---|---|---:|---|---|
| T01 — Confirm course requirements, allowed tools, and submission constraints | Person A | P0 | documentation | 1 | M0 | — |
| T02 — Pin C++ standard and compatible LLVM toolchain | Person B | P0 | infrastructure | 1 | M0 | T01 |
| T03 — Initialize CMake project, build scripts, and minimal test target | Person B | P0 | infrastructure | 1 | M0 | T02 |
| T04 — Add CI workflow for configure, build, and tests | Person B | P1 | infrastructure | 1 | M0 | T03 |
| T05 — Define OptiLang v1 language specification | Person A | P0 | frontend | 1 | M0 | T01 |
| T06 — Define AST, source-location, diagnostics, and module contracts | Person A | P0 | frontend | 1 | M0 | T05 |
| T07 — Create repository documentation, contribution rules, and issue templates | Person B | P1 | documentation | 1 | M0 | T03 |
| T08 — Create GitHub Project board, milestones, labels, and issue backlog | Person B | P0 | infrastructure | 1 | M0 | T01 |
| T09 — Implement Flex lexer and token tests | Person A | P1 | frontend | 2 | M1 | T05, T06 |
| T10 — Implement Bison parser and syntax-error tests | Person A | P1 | frontend | 3 | M1 | T09 |
| T11 — Implement AST node types and ownership rules | Person A | P1 | frontend | 3 | M1 | T06, T10 |
| T12 — Implement symbol table and nested scopes | Person A | P1 | semantic-analysis | 4 | M1 | T11 |
| T13 — Implement semantic analysis and diagnostics | Person A | P1 | semantic-analysis | 4 | M1 | T12 |
| T14 — Implement LLVM IR generation for functions, expressions, and variables | Person A | P1 | llvm | 5 | M1 | T02, T11, T13 |
| T15 — Implement LLVM IR control-flow lowering for if/else, while, and return | Person A | P1 | llvm | 6 | M1 | T14 |
| T16 — Add LLVM IR verification and clear error reporting | Person A | P1 | llvm | 5 | M1 | T14 |
| T17 — Implement compiler CLI and fixed-pipeline baseline mode | Person A | P1 | llvm | 6 | M1 | T03, T14, T16 |
| T18 — Add end-to-end compiler smoke tests and expected outputs | Person A | P1 | llvm | 6 | M1 | T15, T17 |
| T19 — Configure safe O1/O2/O3 candidate pipelines | Person B | P1 | optimization | 7 | M2 | T02, T17 |
| T20 — Define versioned LLVM IR feature schema | Person B | P1 | llvm | 7 | M2 | T14 |
| T21 — Implement deterministic IR feature extractor | Person B | P1 | llvm | 7 | M2 | T20 |
| T22 — Define compiler-to-Python selector input/output contract | Person B | P1 | ml | 7 | M2 | T20 |
| T23 — Build benchmark corpus and expected-output manifests | Person A | P1 | benchmarking | 8 | M2 | T18 |
| T24 — Implement benchmark runner and environment metadata capture | Person B | P1 | benchmarking | 8 | M2 | T19, T23 |
| T25 — Add repeated timing, warm-up, correctness, and binary-size measurement | Person B | P1 | benchmarking | 8 | M2 | T24 |
| T26 — Collect initial pipeline dataset and run data-quality checks | Person B | P1 | benchmarking | 9 | M2 | T21, T25 |
| T27 — Implement ML training and held-out evaluation scripts | Person B | P1 | ml | 10 | M2 | T26 |
| T28 — Implement ML inference, candidate validation, and safe fallback | Person B | P1 | ml | 10 | M2 | T22, T27 |
| T29 — Integrate `--ml-guided` mode with compiler driver | Person A | P1 | ml | 10 | M2 | T17, T21, T28 |
| T30 — Run full correctness regression across configured pipelines | Person A | P1 | llvm | 11 | M3 | T18, T19, T29 |
| T31 — Compare ML selection with fixed O2 and O3 baselines | Person B | P1 | evaluation | 11 | M3 | T26, T29 |
| T32 — Implement equal-budget random-search comparison | Person B | P1 | evaluation | 11 | M3 | T24, T26 |
| T33 — Evaluate unseen programs and prevent train/test leakage | Person B | P1 | evaluation | 11 | M3 | T26, T27 |
| T34 — Analyze speedup, selection regret, overhead, binary size, and variance | Person B | P1 | evaluation | 11 | M3 | T31, T32, T33 |
| T35 — Complete related-work review and state the supported research contribution | Person A | P1 | documentation | 11 | M3 | T01 |
| T36 — Write final report, limitations, and reproducibility appendix | Person A | P1 | documentation | 12 | M3 | T30, T34, T35 |
| T37 — Prepare final presentation and reproducible demo | Person B | P1 | documentation | 12 | M3 | T30, T34, T36 |
| T38 — Final clean-clone verification, release tag, and handoff | Person B | P1 | infrastructure | 12 | M3 | T36, T37 |
| T39 — Optional: test additional curated pass pipelines or ablation study | Person B | P2 | optimization | 12 | M3 | T31, T34 |
| T40 — Optional: compare a second model or analyze feature importance | Person B | P2 | ml | 12 | M3 | T27, T34 |
