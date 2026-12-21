# OptiLearn — Project Specification and Codex Execution Prompt

> **Purpose:** Use this document as the source of truth for building the repository skeleton, initializing the compiler project, and creating a GitHub Projects board with issues split between two teammates.
>
> **Working title:** OptiLearn — An ML-Guided Compiler Optimization Framework  
> **Source language working name:** OptiLang  
> **Primary implementation language:** C++  
> **ML / experiment tooling:** Python  
> **Status:** Initial project specification; confirm course requirements with the instructor before expanding scope.

---

## 1. Project summary

OptiLearn is a small compiler framework that compiles a deliberately limited C-like language into LLVM IR, then uses a machine-learning policy to select among candidate LLVM optimization pipelines. The project evaluates whether an ML-guided selection policy can improve measured execution time or another clearly defined objective compared with fixed optimization levels and a search baseline.

The compiler must preserve program semantics. ML is allowed to choose only among validated, configured optimization candidates; it must not bypass parsing, semantic checks, IR verification, or correctness testing.

### Core research question

Can a lightweight ML model use features extracted from LLVM IR to select an optimization pipeline that performs better on unseen programs than a fixed `-O2`/`-O3` baseline, while accounting for model inference and search/compilation overhead?

This is a research question, not a promised outcome. Results may show improvements, no meaningful difference, or regressions. The evaluation must report the outcome honestly.

### Scope principles

- Build a real compiler frontend for a small language rather than merely wrapping a C compiler.
- Implement the language's AST and semantic analysis ourselves.
- Use Flex/Bison for lexer/parser generation.
- Use LLVM IR and LLVM's backend/optimization infrastructure instead of implementing machine-code generation from scratch.
- Use Python for data collection, model training, inference, and experiment analysis.
- Begin with a simple, reliable end-to-end vertical slice; add research complexity only after it works.
- Keep the ML component modular so the compiler can run in a baseline mode without Python or a trained model.
- Do not claim research novelty until the related-work review has identified a defensible gap. LLVM MLGO and compiler autotuning are relevant prior work to investigate.

---

## 2. Architecture

Expected compilation flow:

1. **Source input** — a `.opt` OptiLang source file.
2. **Lexer** — Flex rules produce tokens and source locations.
3. **Parser** — Bison grammar parses the token stream.
4. **AST** — custom C++ nodes represent the program.
5. **Semantic analysis** — symbol tables, scopes, type checks, declaration/use checks, and diagnostics.
6. **LLVM IR generation** — custom code converts the validated AST into an LLVM module.
7. **IR verification** — run LLVM verification before optimization and after transformations where practical.
8. **Feature extraction** — collect stable numeric features from the generated LLVM IR.
9. **Pipeline selection** — baseline mode uses a fixed pipeline; ML-guided mode scores configured candidates.
10. **Optimization and backend** — run the chosen LLVM pipeline and produce IR, object code, or an executable.
11. **Correctness and benchmarking** — compare program outputs against expected behavior and measure runtime, binary size, and overhead.

The pipeline selector must use a configured allowlist. Never build a shell command by concatenating arbitrary user-controlled text. Prefer safe subprocess argument arrays and capture exit codes/stdout/stderr.

### Initial optimization candidates

For integration testing, begin with LLVM's supported equivalents of:

- `default<O1>`
- `default<O2>`
- `default<O3>`

Check syntax against the pinned LLVM version. These candidates are a starting point, not the final research contribution. Later, add a small curated set of candidate pass pipelines or pass sequences if time and the LLVM API permit. Compare against fixed baselines and a random-search baseline with an equal evaluation budget.

### ML policy

The first implementation may use a scikit-learn model such as Random Forest. XGBoost is optional, not a required dependency. Keep model training and inference behind a clear interface.

Before training, define the prediction target precisely. Reasonable initial choices include:
- predicting runtime for each `(program, pipeline)` pair and choosing the lowest predicted runtime; or
- predicting a performance score / rank for each candidate.

Do not call an arbitrary output a “score” without defining its meaning. Record the model version and the selected candidate.

The model must have a safe fallback to a known fixed pipeline if the model is missing, invalid, times out, or returns an unknown candidate.

---

## 3. OptiLang initial language scope

Keep the first version small and explicitly document unsupported constructs.

### Initial supported constructs

- `int` type
- integer literals and variable declarations
- assignment
- arithmetic: `+`, `-`, `*`, `/`, `%` (implement only operators agreed in the grammar and test division-by-zero behavior)
- comparisons: `==`, `!=`, `<`, `<=`, `>`, `>=`
- blocks and lexical scopes
- `if` / `else`
- `while`
- functions and `return`
- a `main` entry point
- line/column-aware lexical, syntax, and semantic diagnostics

### Example source

```c
int main() {
    int n = 100;
    int sum = 0;
    while (n > 0) {
        sum = sum + n;
        n = n - 1;
    }
    return sum;
}
```

Document any limitations around function parameters, local variables, return types, and calling conventions before implementing them. Avoid silently accepting unsupported syntax.

### Semantic checks to implement

- duplicate declaration in the same scope
- use of undeclared variables/functions
- invalid assignment or return types
- invalid function calls and argument counts/types, if calls are in the first grammar
- `return` compatibility with the declared function return type
- scope resolution for nested blocks
- clear diagnostics with line and column

---

## 4. Recommended repository layout

Create this structure, adjusting only when a real build constraint requires it. Generated Flex/Bison files belong in the build directory and should not be manually edited.

```text
optilearn/
├── CMakeLists.txt
├── README.md
├── LICENSE
├── .gitignore
├── .editorconfig
├── docs/
│   ├── project-spec.md
│   ├── language-spec.md
│   ├── architecture.md
│   ├── experiment-protocol.md
│   └── decisions/
├── grammar/
│   ├── lexer.l
│   └── parser.y
├── include/
│   ├── ast/
│   │   ├── ast.hpp
│   │   └── ast_visitor.hpp
│   ├── frontend/
│   │   ├── source_location.hpp
│   │   └── diagnostics.hpp
│   ├── semantic/
│   │   ├── symbol_table.hpp
│   │   └── semantic_analyzer.hpp
│   ├── ir/
│   │   └── llvm_ir_generator.hpp
│   ├── optimizer/
│   │   ├── feature_extractor.hpp
│   │   └── pipeline_selector.hpp
│   └── driver/
│       └── compiler.hpp
├── src/
│   ├── main.cpp
│   ├── ast/
│   ├── frontend/
│   ├── semantic/
│   ├── ir/
│   ├── optimizer/
│   └── driver/
├── ml/
│   ├── requirements.txt
│   ├── extract_dataset.py
│   ├── train.py
│   ├── predict.py
│   ├── evaluate.py
│   └── models/
│       └── .gitkeep
├── config/
│   └── pipelines.json
├── tests/
│   ├── lexer/
│   ├── parser/
│   ├── semantic/
│   ├── ir/
│   ├── optimizer/
│   └── end_to_end/
├── benchmarks/
│   ├── sources/
│   ├── expected/
│   └── manifests/
├── scripts/
│   ├── build.sh
│   ├── run_tests.sh
│   └── run_benchmarks.py
└── results/
    └── .gitkeep
```

Keep generated binaries, build directories, caches, local datasets, and large benchmark outputs out of Git. Check in small manifests and reproducible scripts instead of large raw results.

---

## 5. Interfaces and module contracts

These are conceptual contracts. The implementation may refine details, but modules should agree on contracts before coding in parallel.

### AST

- Use clear ownership, preferably `std::unique_ptr` for owned child nodes.
- Represent expressions, statements, declarations, functions, and the program root.
- Preserve source locations on nodes or in a consistent side structure.
- Use visitor interfaces only if they simplify semantic analysis and IR generation; avoid overengineering.

### Semantic analysis

A conceptual interface:

```cpp
struct Diagnostic {
    std::string message;
    int line = 0;
    int column = 0;
};

struct SemanticResult {
    bool success = false;
    std::vector<Diagnostic> diagnostics;
};

class SemanticAnalyzer {
public:
    SemanticResult analyze(const Program& program);
};
```

### LLVM IR generation

- Use LLVM C++ APIs such as `LLVMContext`, `Module`, and `IRBuilder`.
- Define lifetime/ownership rules for `LLVMContext` and `Module` explicitly; the context must outlive objects that depend on it.
- Expose methods conceptually equivalent to `generate(const Program&)`, `verify(...)`, and `writeIR(...)`.
- Produce deterministic, verifier-valid IR for supported source programs.
- Handle control-flow blocks and terminators correctly for `if`, `while`, and `return`.

### Feature extraction

Start with stable, explainable features such as:

- instruction count
- basic block count
- function count
- branch count
- integer add/subtract/multiply/divide counts
- load/store counts
- PHI node count
- loop-related indicators only if extraction is reliable and documented

Define every feature and its units in `docs/experiment-protocol.md`. Handle missing features consistently (usually zero) and version the feature schema.

### Pipeline selector

Conceptual data structures:

```cpp
struct PipelineCandidate {
    std::string id;
    std::string llvmPipeline;
};

struct SelectionResult {
    std::string pipelineId;
    double predictedScore = 0.0;
};
```

The final selector should return the candidate ID and a documented prediction value. Validate that the returned ID exists in `config/pipelines.json`.

### ML input/output contract

A possible input payload:

```json
{
  "schema_version": 1,
  "program_id": "sum_loop_001",
  "features": {
    "instruction_count": 24,
    "basic_block_count": 3,
    "function_count": 1,
    "branch_count": 1,
    "add_count": 2,
    "mul_count": 0,
    "load_count": 2,
    "store_count": 2
  },
  "candidates": ["O1", "O2", "O3"]
}
```

A possible output payload:

```json
{
  "schema_version": 1,
  "selected_pipeline": "O2",
  "predicted_runtime_ns": 12345.0,
  "model_version": "baseline-rf-v1"
}
```

These values are examples only, not real measurements. Update names and fields to match the target actually trained. If the model predicts rank or speedup rather than runtime, change the schema and documentation accordingly.

---

## 6. Build and development environment

### Required / expected tools

- C++ compiler supporting the chosen C++ standard
- CMake
- Flex
- Bison
- LLVM development libraries and tools (`llvm-config`, `clang`, `opt`, and other version-matched tools as needed)
- Python 3
- Python virtual environment
- scikit-learn; XGBoost optional
- Git and GitHub CLI (`gh`) for repository/project automation

Pin and document one compatible LLVM version. Do not mix `clang`, `opt`, `llvm-config`, and LLVM C++ libraries from incompatible versions.

Check the environment with:

```bash
g++ --version
cmake --version
flex --version
bison --version
llvm-config --version
clang --version
opt --version
python3 --version
gh --version
```

If a tool is missing, document the blocker and give OS-specific installation instructions in the README. Do not silently assume it is installed.

### CLI target

A target interface to work toward:

```bash
optilearn compile benchmarks/sources/sum.opt \
  --ml-guided \
  --emit-exe build/sum
```

Also support useful debugging outputs, such as emitting LLVM IR and selecting a fixed pipeline. Exact CLI syntax may change, but the README must show working commands.

### Initial smoke-test milestone

The first vertical slice is complete when:

1. the project configures and builds;
2. a valid OptiLang example parses;
3. semantic analysis succeeds;
4. LLVM IR is emitted;
5. LLVM's verifier accepts the IR;
6. a small program can be compiled and run;
7. invalid source produces a useful diagnostic and a nonzero exit status.

Do not begin full ML experimentation until this baseline works.

---

## 7. ML dataset and experimental protocol

### Dataset schema

Store one row per `(program, pipeline, run/measurement)` or use a documented normalized schema. Include at least:

- `program_id`
- `program_family` or another grouping field for split hygiene
- `pipeline_id`
- feature columns with schema version
- `compile_time_ms`
- `runtime_median_ns` (or a clearly documented runtime unit)
- `binary_size_bytes`
- `correctness_passed`
- run metadata: compiler/LLVM version, machine, OS, benchmark configuration, and repetition identifier

Do not train on measurements from incorrect outputs. Exclude failed correctness cases from optimization selection and record the failures.

### Benchmark rules

- Use small, deterministic benchmark programs with expected results.
- Verify correctness for every candidate before trusting performance measurements.
- Warm up where appropriate and repeat each measurement enough times to reduce noise.
- Report medians and dispersion (for example, IQR or standard deviation) rather than cherry-picking a single run.
- Fix and record hardware, OS, compiler/LLVM version, build configuration, and benchmark commands.
- Separate model inference time, pipeline compilation/search cost, and program execution time.
- Prevent train/test leakage by splitting by program or program family, not by randomly splitting repeated measurements of the same program.
- Compare against fixed `-O2` and `-O3` baselines.
- Include random search or another equal-budget search baseline when feasible.
- Record negative results and regressions.

### Metrics

Report, as appropriate:

- runtime speedup relative to `-O2` and `-O3`
- binary-size change
- compile-time / selection overhead
- selection regret versus the best measured candidate for each held-out program
- correctness pass rate
- generalization on unseen programs/program families
- variability and confidence/uncertainty where the sample size supports it

Clearly define speedup convention, e.g. `baseline_runtime / selected_runtime`, so values above 1 mean faster execution.

### Research discipline

- Start with a related-work review including LLVM MLGO and compiler autotuning / phase-ordering work.
- Do not claim novelty merely because the implementation uses ML.
- State the actual contribution after the review: for example, a constrained candidate-pipeline selector for a defined language/workload, a reproducible evaluation, or an analysis of when the policy helps or fails.
- Treat publication as a possibility, not a guarantee.

---

## 8. Team split: two people

Use these role labels until real GitHub usernames are supplied.

### Person A — Compiler Frontend and Integration

**Owns:**
- language specification and grammar implementation
- Flex lexer and Bison parser
- AST design and implementation
- symbol table and semantic analysis
- diagnostics and source locations
- LLVM IR generation for supported constructs
- correctness-focused frontend and end-to-end tests
- integration of the frontend with the compiler driver

**Expected deliverables:**
- `docs/language-spec.md`
- `grammar/lexer.l`, `grammar/parser.y`
- AST headers and source
- semantic analyzer and tests
- LLVM IR generator and tests
- a working source-to-verified-LLVM-IR baseline

### Person B — ML Optimizer, Tooling, and Evaluation

**Owns:**
- initial CMake/LLVM development setup and reproducible build scripts (coordinate with Person A)
- optimization candidate configuration
- feature extractor interface and feature definitions
- benchmark harness and dataset schema
- collection of pipeline performance measurements
- model training and inference
- baseline and equal-budget random-search comparisons
- evaluation plots/tables and experiment protocol
- integration of the selector with the compiler driver

**Expected deliverables:**
- `config/pipelines.json`
- `ml/requirements.txt`, `train.py`, `predict.py`, `evaluate.py`
- benchmark scripts and manifests
- dataset schema and experiment documentation
- reproducible evaluation results

### Shared responsibilities

- Agree on grammar, AST node contracts, feature schema, JSON schema, and CLI before parallel implementation.
- Review each other's pull requests.
- Keep `main` buildable.
- Integrate frequently; do not leave integration until the final week.
- Both contribute to research literature review, final report, and presentation.

### GitHub assignment rule

Assign issues to the real GitHub usernames for Person A and Person B. If usernames are not provided to Codex, it must ask for them or create clearly labeled unassigned issues grouped by role and explain how to assign them. It must not invent GitHub usernames or claim assignments succeeded when they did not.

---

## 9. Suggested milestones and issue backlog

Create GitHub issues for each task below. Use labels such as `frontend`, `llvm`, `ml`, `benchmark`, `docs`, `testing`, `integration`, `research`, `priority:P0`, `priority:P1`, and `priority:P2`. Add estimates only if the team agrees on a scale. Each issue should have an objective, acceptance criteria, dependencies, owner role, and definition of done.

### Milestone 0 — Project setup and design

1. **P0 — Confirm course requirements and project boundaries** — Shared  
   Acceptance: requirements and allowed tools documented; unresolved questions listed.
2. **P0 — Pin C++ standard and compatible LLVM version** — Person B, with Person A review  
   Acceptance: version matrix and installation notes documented.
3. **P0 — Initialize CMake project and CI build/test workflow** — Person B  
   Acceptance: clean configure/build works on the target environment; CI runs build and tests.
4. **P0 — Define OptiLang grammar and language specification** — Person A  
   Acceptance: supported constructs, precedence, associativity, types, scope, and unsupported features documented.
5. **P0 — Agree on AST and module interfaces** — Shared  
   Acceptance: interface contracts checked in before parallel modules diverge.

### Milestone 1 — Frontend and baseline compiler

6. **P1 — Implement Flex lexer and source locations** — Person A  
   Acceptance: token tests cover keywords, identifiers, literals, operators, comments, and lexical errors.
7. **P1 — Implement Bison parser** — Person A  
   Acceptance: valid/invalid syntax tests; precedence and associativity verified.
8. **P1 — Implement AST nodes and visitors (if needed)** — Person A  
   Acceptance: AST represents all supported constructs with clear ownership.
9. **P1 — Implement symbol table and scope handling** — Person A  
   Acceptance: nested scopes and duplicate declarations tested.
10. **P1 — Implement semantic analysis and diagnostics** — Person A  
    Acceptance: undeclared identifiers, type mismatches, invalid returns, and scope errors are detected.
11. **P1 — Implement LLVM IR generation for expressions and variables** — Person A  
    Acceptance: emitted IR passes LLVM verification for covered tests.
12. **P1 — Implement LLVM IR control flow (`if`, `while`, `return`)** — Person A  
    Acceptance: correct blocks and terminators; tests execute with expected results.
13. **P1 — Implement compiler CLI and baseline fixed-pipeline mode** — Shared (Person A driver; Person B tool integration)  
    Acceptance: documented command compiles and runs the sample program.

### Milestone 2 — Optimization selection and dataset

14. **P1 — Define candidate pipeline configuration and safe allowlist** — Person B  
    Acceptance: O1/O2/O3 candidates work with pinned LLVM; invalid candidate IDs rejected.
15. **P1 — Define feature schema and implement IR feature extraction** — Person B, with Person A review  
    Acceptance: features are documented, deterministic where expected, and tested on known IR.
16. **P1 — Build benchmark corpus and expected outputs** — Shared (Person A correctness tests; Person B benchmark manifests)  
    Acceptance: each program has an ID, expected behavior, and documented purpose.
17. **P1 — Implement benchmark runner and repeated measurements** — Person B  
    Acceptance: stores runtime, compile time, binary size, correctness, and environment metadata.
18. **P1 — Collect initial pipeline dataset** — Person B  
    Acceptance: only correctness-passing outputs contribute to model training; schema documented.
19. **P1 — Implement ML training and inference contract** — Person B  
    Acceptance: reproducible training, held-out program evaluation, versioned model artifact, defined prediction target.
20. **P1 — Integrate ML selection with compiler driver and fallback** — Shared (Person B selector; Person A driver)  
    Acceptance: ML-guided mode selects a valid candidate; fixed mode works without a model; failures safely fall back or report an explicit error.

### Milestone 3 — Evaluation and final deliverables

21. **P1 — Compare against fixed O2/O3 baselines** — Person B  
    Acceptance: reproducible summary of speedup, size, overhead, and correctness.
22. **P1 — Add equal-budget random-search comparison** — Person B  
    Acceptance: candidate budget and measurement protocol match the ML comparison.
23. **P1 — Prevent data leakage and evaluate unseen programs** — Person B  
    Acceptance: split is by program/program family and methodology is documented.
24. **P1 — Run end-to-end regression and correctness suite** — Shared  
    Acceptance: all supported language constructs have positive and negative tests.
25. **P1 — Write research report and limitations section** — Shared  
    Acceptance: related work, methodology, results, limitations, reproducibility, and honest conclusions.
26. **P2 — Add ablation or expanded candidate pipelines** — Person B, with Person A support  
    Acceptance: added only if core system is stable and the experiment has a clear question.
27. **P2 — Prepare final presentation and demo** — Shared  
    Acceptance: short reproducible demo and evidence-backed claims.

---

## 10. Suggested two-week kickoff plan

### Week 1

- **Day 1:** Freeze the first language subset, LLVM version, repository conventions, module contracts, and issue ownership.
- **Day 2:** Implement lexer and token tests (Person A); confirm CMake/LLVM setup and a tiny LLVM IR smoke test (Person B).
- **Day 3:** Implement parser and syntax-error tests (Person A); get the minimal compiler target and CI building (Person B).
- **Day 4:** Implement AST nodes and ownership rules (Person A); prototype the fixed LLVM optimization pipeline invocation (Person B).
- **Day 5:** Run frontend tests and review interfaces together; agree on the end-to-end example.

### Week 2

- **Day 6:** Implement symbol table and scopes (Person A); draft benchmark corpus/manifests and experiment metadata (Person B).
- **Day 7:** Implement semantic checks (Person A); validate the configured O1/O2/O3 pipeline syntax (Person B).
- **Day 8:** Generate LLVM IR for declarations and expressions (Person A); define feature schema and JSON contracts (Person B).
- **Day 9:** Add `if`, `while`, and `return` lowering (Person A); prototype feature extraction and benchmark-runner interfaces (Person B).
- **Day 10:** Integrate a complete smoke test: OptiLang source → AST → semantic checks → verified LLVM IR → executable. ML can still be a stub at this milestone.

This schedule is a suggested kickoff, not a substitute for the instructor's deadlines or team availability.

---

## 11. Definition of done

A task is complete only when:
- its acceptance criteria are met;
- relevant tests pass;
- code builds with the documented toolchain;
- errors are surfaced clearly;
- documentation is updated;
- no generated build artifacts or secrets are committed;
- the change is reviewed and merged through a pull request where practical.

The initial skeleton is complete when the repository builds, all planned directories/configuration/docs exist, a placeholder CLI and test target are present, CI is configured, and a small documented smoke test can run. Do not create fake implementations that claim to compile programs or train a useful model when they do not.

---

# 12. Copy/paste prompt for Codex

Use the following prompt in Codex from the local project workspace. Replace the two GitHub usernames before asking Codex to assign issues if you already know them.

---

You are acting as the repository setup engineer and technical project manager for **OptiLearn — An ML-Guided Compiler Optimization Framework**. Use the checked-in `docs/project-spec.md` as the source of truth. If this file is not yet present, create it from the supplied project specification before proceeding.

## Objectives

1. Create a clean, buildable repository skeleton for OptiLearn.
2. Implement only the minimal scaffolding required to prove the build/test workflow; do not pretend the compiler or ML model is implemented.
3. Create or initialize a GitHub repository and push the skeleton.
4. Create a GitHub Projects board for the project.
5. Create GitHub Issues for the backlog in `docs/project-spec.md`, group them into milestones, apply labels, and assign work between two people based on the role split.
6. Make the work actionable with dependencies, acceptance criteria, and clear definitions of done.

## Team

- **Person A — Compiler Frontend and Integration:** language specification, Flex/Bison, AST, symbol table, semantic analysis, LLVM IR generation, frontend correctness tests, compiler-driver integration.
- **Person B — ML Optimizer, Tooling, and Evaluation:** CMake/LLVM setup coordination, pipeline configuration, IR feature extraction, benchmark harness, dataset, model training/inference, baselines, evaluation, reproducibility.
- **Shared:** architecture contracts, integration, code reviews, related-work review, final report, and presentation.

GitHub username for Person A: `REPLACE_WITH_PERSON_A_GITHUB_USERNAME`  
GitHub username for Person B: `REPLACE_WITH_PERSON_B_GITHUB_USERNAME`

If either placeholder remains unchanged, ask me for the missing username(s) before assigning issues. Do not guess usernames. You may still create the repository, project board, labels, milestones, and unassigned issues while waiting, if the GitHub tooling permits it.

## Execution rules

- First inspect the current working directory, Git status, available files, `gh auth status`, and installed build tools. Do not overwrite existing user work.
- If this directory is already a repository, inspect its remotes and current branch before changing anything. Preserve existing files and history.
- Never print, store, commit, or expose GitHub tokens or secrets. Use the authenticated GitHub CLI session or approved tooling.
- Before creating a new remote repository, check whether a repository with the intended name already exists under the authenticated account/org. If it exists, inspect it and use it only if it is clearly the intended project; do not overwrite an unrelated repository.
- Use `optilearn` as the default repository name. Ask me for an organization/name decision only if required by the authenticated account or if an existing repository creates ambiguity.
- Do not claim an action succeeded unless the command/tool confirms success. At the end, report exact URLs for the repository and project board, issue counts, milestones, labels, assignments, and any blocked actions.
- Prefer small, reviewable commits. Do not make a huge generated commit.
- Do not commit local model files, build outputs, virtual environments, large raw benchmark data, or credentials.
- Keep the default branch buildable. Use branches and pull requests where practical.
- If GitHub Projects creation or assignment is unsupported by the available permissions/CLI version, explain the blocker and provide the exact manual next step. Do not silently substitute a markdown checklist for the requested board.

## Repository skeleton

Create the structure described in `docs/project-spec.md`, including:
- `CMakeLists.txt`, `README.md`, `.gitignore`, `.editorconfig`
- `docs/project-spec.md`, `docs/language-spec.md`, `docs/architecture.md`, `docs/experiment-protocol.md`
- `grammar/lexer.l`, `grammar/parser.y`
- `include/` and `src/` module placeholders
- `ml/requirements.txt` and explicit placeholder scripts for dataset extraction, training, prediction, and evaluation
- `config/pipelines.json`
- `tests/` subdirectories and at least a minimal smoke-test target
- `benchmarks/` and `results/` placeholders
- `scripts/build.sh`, `scripts/run_tests.sh`, and a benchmark-runner placeholder

The skeleton must be honest and buildable. It is acceptable to have a CLI that reports “not implemented yet” for unfinished compile stages. Do not create fake ML predictions, fake benchmark results, or fake successful compilation. Add TODO comments that link to the relevant GitHub issue numbers after issues are created, if feasible.

## Build configuration requirements

- Use CMake and C++ for the compiler skeleton.
- Detect Flex, Bison, and LLVM explicitly. Do not silently compile against a random LLVM version.
- If LLVM development libraries are unavailable in the current environment, make the baseline skeleton's configuration behavior clear: either provide a documented option to build the non-LLVM scaffolding or fail with a helpful message when the LLVM-dependent target is enabled.
- Pin/document the intended LLVM version only after checking compatibility with the environment. Do not invent a tested version.
- Keep generated Flex/Bison sources in the build directory.
- Add a minimal test target and GitHub Actions workflow for the build/tests that can run on a documented supported environment.
- Keep `ml/requirements.txt` minimal. Use scikit-learn as the initial required ML library; list XGBoost as optional unless implementation decisions change.
- Add a valid, documented example `benchmarks/sources/sum.opt`, but do not claim it compiles until the compiler path actually exists.

## GitHub Project board

Create a board named **OptiLearn Development Roadmap**. Use a clear board/table layout with at least these fields:
- Status: `Backlog`, `Ready`, `In Progress`, `In Review`, `Done`
- Priority: `P0`, `P1`, `P2`
- Owner / Assignee
- Milestone
- Area: `frontend`, `llvm`, `ml`, `benchmark`, `docs`, `testing`, `integration`, `research`

Create the milestones:
1. `M0 — Project Setup and Design`
2. `M1 — Frontend and Baseline Compiler`
3. `M2 — Optimization Selection and Dataset`
4. `M3 — Evaluation and Final Deliverables`

Create labels that align with the fields and the spec. Create one GitHub Issue per backlog item in Section 9 of `docs/project-spec.md` (27 issues total), unless the API has a hard limit. Each issue should contain:
- objective / context
- acceptance criteria as checkboxes
- owner role and assigned person when usernames are available
- dependencies on other issues, using issue references after creation
- milestone and labels
- a concise definition of done

Use issue titles from the backlog as the starting point. Avoid duplicate issues if matching issues already exist. If you find existing relevant issues, report them and update only when appropriate rather than duplicating them.

Assign tasks according to the owner roles in Section 9. Shared tasks may be assigned to one accountable owner and tagged `integration` or noted as shared; avoid assigning every task to both people. Balance the workload reasonably while respecting the ownership split.

## GitHub integration sequence

1. Inspect authentication, repository, permissions, and available `gh` features.
2. Create the local skeleton and verify its documented build/test path.
3. Create or select the correct GitHub repository.
4. Commit and push the skeleton.
5. Create labels and milestones.
6. Create issues with acceptance criteria and dependencies.
7. Create the GitHub Project board and add the issues.
8. Set initial status to `Backlog` or `Ready` based on dependencies; do not mark unfinished work `Done`.
9. Assign issues after verifying usernames.
10. Add repository links and contribution instructions to `README.md`.
11. Verify the remote repo, board, milestones, issues, assignments, and CI workflow.

If the installed `gh` CLI cannot create the Projects board directly, inspect available `gh project` commands and authenticated scopes first. Ask for authorization only when needed; never work around access restrictions by exposing credentials. If an action requires browser confirmation or additional permissions, pause and tell me exactly what I need to approve.

## Final response

When finished, summarize:
- repository URL and default branch
- project board URL
- number of issues created or reused
- milestones and labels
- how many issues are assigned to Person A and Person B
- build/test commands and their actual results
- anything not completed and the precise reason
- the next three recommended tasks

Do not report the project as complete: this task creates the skeleton and project-management setup, not the full compiler or the ML optimization system.


---

# 13. Full project timeline and delivery plan

> **This section supersedes the two-week kickoff plan as the overall project schedule.** The two-week plan remains the initial sprint. This timeline is expressed in relative weeks because the course deadline and team availability have not been provided. Once the deadline is known, map Week 1 to the actual start date and adjust durations without removing dependencies or validation gates.

## 13.1 Timeline overview

| Phase | Weeks | Main outcome | Exit gate |
|---|---:|---|---|
| P0 — Requirements and setup | 1 | Agreed scope, repository, CI, LLVM/toolchain decision, task board | Clean skeleton builds and contracts are documented |
| P1 — Language frontend | 2–3 | Lexer, parser, AST, diagnostics | Valid programs parse; invalid syntax is rejected with locations |
| P2 — Semantic analysis | 4 | Symbol table, scopes, type/return checks | Positive and negative semantic tests pass |
| P3 — LLVM baseline compiler | 5–6 | AST-to-LLVM IR, verifier, baseline executable | End-to-end programs compile and produce expected results |
| P4 — Optimization and instrumentation | 7 | Fixed candidate pipelines, feature extraction, safe selector interface | Candidate pipelines run and feature schema is stable |
| P5 — Benchmark corpus and dataset | 8–9 | Benchmark harness, correctness checks, repeated measurements, dataset | Reproducible dataset with metadata and correctness status |
| P6 — ML model and integration | 10 | Trained selector, inference interface, safe fallback | ML-guided mode selects a configured candidate and can be compared with baselines |
| P7 — Evaluation and research analysis | 11 | Held-out evaluation, O2/O3 and equal-budget random-search comparisons | Metrics and limitations are reproducible and evidence-backed |
| P8 — Hardening and final delivery | 12 | Regression tests, report, demo, presentation, tagged release | Fresh-clone instructions and final demo work |

**Critical path:** toolchain/build → language grammar and AST contract → parser → semantic analysis → LLVM IR generation → verifier and executable correctness → candidate pipeline execution → feature extraction and benchmark harness → dataset → ML model → held-out evaluation → final report.

The ML model must not become a blocker for completing the basic compiler. Maintain a fixed-pipeline baseline throughout the project.

## 13.2 Week-by-week plan

### Week 1 — Scope, design, repository, and toolchain

**Person A**
- Draft and review `docs/language-spec.md`.
- Agree on grammar, AST ownership, source-location representation, diagnostics, and semantic rules.
- Create an AST/interface design note and frontend test plan.

**Person B**
- Inspect the available environment and identify compatible CMake, Flex, Bison, and LLVM tools.
- Set up CMake, build scripts, Python environment instructions, and CI.
- Draft `config/pipelines.json` and the benchmark metadata schema without inventing measured results.

**Shared**
- Confirm instructor requirements and whether LLVM, Flex/Bison, Python libraries, and generated parser tools are permitted.
- Create the GitHub repository, board, milestones, labels, issues, and assignments.
- Agree on code style, branch/PR rules, and a daily integration habit.

**Deliverables:** repository skeleton, project specification, language specification draft, architecture contract, successful scaffold build/test.

**Exit gate:** both teammates can clone the repository and run the documented build/test commands, or all environment blockers are documented with a concrete resolution plan.

### Week 2 — Lexer and LLVM smoke test

**Person A**
- Implement tokens for keywords, identifiers, integer literals, punctuation, arithmetic/comparison operators, comments, and invalid characters.
- Add lexer tests and source locations.

**Person B**
- Confirm the LLVM version and run a tiny standalone LLVM IR verification/optimization smoke test.
- Document exact tool versions and supported optimization pipeline syntax.
- Ensure CI can build the non-LLVM scaffold or LLVM target according to the chosen configuration.

**Shared**
- Review grammar and AST contract before parser implementation.
- Check that generated files stay in the build directory.

**Deliverables:** lexer, token tests, verified LLVM smoke-test fixture, environment documentation.

### Week 3 — Parser and AST

**Person A**
- Implement Bison grammar and AST nodes for declarations, functions, blocks, expressions, assignment, `if`, `while`, and `return`, limited to the agreed language subset.
- Add parser tests for precedence, associativity, nested blocks, malformed syntax, and unsupported constructs.

**Person B**
- Prepare the benchmark manifest format and sample benchmark IDs.
- Prototype the benchmark runner's metadata/output format with a placeholder program; do not present placeholder timings as valid results.

**Shared**
- Integrate the sample `sum.opt` source and document expected behavior.

**Deliverables:** parser, AST, syntax diagnostics, benchmark manifest schema.

### Week 4 — Semantic analysis

**Person A**
- Implement symbol tables, nested scopes, declaration lookup, duplicate declaration checks, undeclared identifier/function checks, type checking, and return validation.
- Add positive and negative semantic tests.
- Ensure invalid programs do not proceed to LLVM IR generation.

**Person B**
- Finalize candidate IDs and validate `O1`/`O2`/`O3` pipeline invocation for the pinned LLVM version.
- Draft the exact prediction target and feature definitions.

**Shared**
- Review the language subset for ambiguity and freeze v1 grammar unless a correctness issue requires a change.

**Deliverables:** semantic analyzer, diagnostics, frozen language v1, candidate configuration.

### Week 5 — LLVM IR generation for straight-line code

**Person A**
- Implement LLVM IR generation for functions, integer literals, variable declarations, arithmetic expressions, assignments, and returns.
- Establish ownership/lifetime rules for `LLVMContext` and `Module`.
- Verify every generated module.

**Person B**
- Implement or prototype safe command invocation for configured LLVM tools, with argument arrays, captured logs, and explicit exit-code checks.
- Define baseline mode and output paths.

**Shared**
- Test a small arithmetic program from source through verified IR.

**Deliverables:** straight-line source-to-IR path, IR tests, baseline CLI skeleton.

### Week 6 — Control flow and executable baseline

**Person A**
- Lower `if`/`else` and `while` into valid basic blocks and branch instructions.
- Handle return/terminator placement correctly.
- Add end-to-end correctness tests.

**Person B**
- Integrate fixed optimization pipeline invocation and output artifact management.
- Add a smoke benchmark runner with correctness checks.

**Shared**
- Compile and execute at least three small programs, including the sum-loop example.
- Test malformed source, semantic errors, and LLVM verifier failures.

**Deliverables:** working baseline compiler for the agreed language subset, verified IR, executable smoke tests.

**Gate:** do not start large-scale data collection until this gate passes.

### Week 7 — Feature extraction and selector interface

**Person A**
- Fix frontend/IR bugs discovered by integration.
- Add regression tests for every supported language construct.

**Person B**
- Implement deterministic feature extraction from LLVM IR.
- Document feature names, definitions, units, schema version, and missing-feature behavior.
- Implement pipeline selector interfaces, candidate allowlist, and fallback behavior.

**Shared**
- Freeze the C++↔Python interface (JSON or another documented format).
- Decide how to measure runtime, binary size, compilation time, and selection overhead.

**Deliverables:** feature extractor, candidate allowlist, interface contract, selector stub with explicit “model unavailable” behavior.

### Week 8 — Benchmark corpus and measurement harness

**Person A**
- Add benchmark programs that exercise arithmetic, branches, loops, and functions within OptiLang's supported subset.
- Supply expected outputs and test correctness.

**Person B**
- Implement repeated timing, warm-up policy, binary-size collection, compilation-time collection, metadata capture, and structured results.
- Add a reproducible command to run the benchmark suite.

**Shared**
- Review benchmark diversity and prevent accidental duplicate or trivial programs from dominating results.

**Deliverables:** benchmark corpus v1, harness, environment metadata, correctness gate.

### Week 9 — Dataset collection and quality checks

**Person A**
- Audit generated programs and expected outputs; add edge cases and regressions.
- Investigate any correctness failures before accepting their measurements.

**Person B**
- Run each configured candidate on each benchmark, repeat measurements, and store structured raw results.
- Validate missingness, duplicate measurements, outliers, units, version consistency, and correctness flags.
- Keep raw data and derived summaries distinguishable.

**Shared**
- Agree on train/validation/test split by program or program family.
- Record the random seed and dataset version.

**Deliverables:** versioned dataset, data-quality report, split definition, measurement protocol.

### Week 10 — Model training and ML-guided integration

**Person A**
- Integrate the selector call into the compiler driver behind a flag such as `--ml-guided`.
- Ensure baseline mode does not require a trained model.
- Add tests for invalid selector output, missing model, and inference failure.

**Person B**
- Train a simple baseline model, preferably scikit-learn Random Forest first.
- Define the target as predicted runtime, rank, or another explicit quantity.
- Evaluate on held-out programs; record model version and training configuration.
- Implement inference output validation and fallback.

**Shared**
- Run end-to-end ML-guided compilation and compare selected candidates with the fixed baseline.
- Do not use test data to tune the model.

**Deliverables:** reproducible training/inference scripts, model artifact or documented training command, ML-guided CLI path, fallback tests.

### Week 11 — Evaluation, baselines, and research analysis

**Person A**
- Run complete correctness regression tests for all candidate pipelines.
- Investigate miscompilations or pipeline failures and document unsupported cases.

**Person B**
- Compare ML selection with fixed `O2`, fixed `O3`, and an equal-budget random-search baseline where feasible.
- Report runtime speedup, binary-size change, compile/selection overhead, correctness rate, and selection regret.
- Analyze generalization on unseen programs and performance variability.

**Shared**
- Conduct a related-work check, including LLVM MLGO and compiler autotuning/phase-ordering research.
- Identify the actual contribution and limitations; do not claim novelty without evidence.
- Prepare plots/tables from reproducible scripts, not manually fabricated numbers.

**Deliverables:** evaluation report, plots/tables, limitations, reproducibility checklist.

### Week 12 — Hardening, report, presentation, and release

**Person A**
- Fix high-priority correctness defects, improve diagnostics, and finalize language documentation.
- Review README instructions from a clean checkout.

**Person B**
- Re-run final experiments from the documented commands.
- Freeze result tables and record machine/compiler/model versions.
- Confirm benchmark scripts and model workflow can be repeated.

**Shared**
- Write the final report: problem, related work, design, methodology, implementation, evaluation, threats to validity, limitations, and future work.
- Prepare a short demo and presentation.
- Tag a release and ensure the default branch builds.

**Deliverables:** release candidate, final report, presentation, demo script, known-limitations list.

## 13.3 Schedule management rules

- Treat Week 1 as the project start, not as a calendar date.
- If the actual deadline is shorter than 12 weeks, reduce scope before reducing correctness and reproducibility checks. Prioritize the baseline compiler, a small candidate set, and a defensible evaluation.
- If the project is delayed, defer expanded/custom pass pipelines and ablation studies before cutting correctness tests or the fixed baseline.
- Review the board at least twice a week. Every active issue must have one accountable owner, a clear acceptance criterion, and a next action.
- Use dependency links (`blocked by` / `blocks`) and do not start dependent work early unless a clearly documented stub allows parallel progress.
- Every Friday (or end of each project week), record: completed issues, blocked issues, evidence of working behavior, and next week's target.
- Do not mark a milestone complete until its exit gate passes.

---

# 14. Expanded GitHub issue plan

Create the issues below as separate GitHub Issues. The `Week` column is the planned execution window; it is not a calendar deadline. Each issue should include its owner role, milestone, labels, dependencies, acceptance criteria, and a concise definition of done. Use one accountable assignee per issue; note shared contributors in the issue body.

**Priority meaning**
- `P0`: blocks repository setup or the critical path.
- `P1`: required for the minimum viable project.
- `P2`: valuable extension if time permits.

## Milestone M0 — Project Setup and Design (Week 1)

| ID | Issue title | Owner | Priority | Depends on |
|---|---|---|---|---|
| T01 | Confirm course requirements, allowed tools, and submission constraints | Shared; accountable Person A | P0 | — |
| T02 | Pin C++ standard and compatible LLVM toolchain | Person B | P0 | T01 |
| T03 | Initialize CMake project, build scripts, and minimal test target | Person B | P0 | T02 |
| T04 | Add CI workflow for configure, build, and tests | Person B | P1 | T03 |
| T05 | Define OptiLang v1 language specification | Person A | P0 | T01 |
| T06 | Define AST, source-location, diagnostics, and module contracts | Shared; accountable Person A | P0 | T05 |
| T07 | Create repository documentation, contribution rules, and issue templates | Person B | P1 | T03 |
| T08 | Create GitHub Project board, milestones, labels, and issue backlog | Shared; accountable Person B | P0 | T01 |

## Milestone M1 — Frontend and Baseline Compiler (Weeks 2–6)

| ID | Issue title | Owner | Priority | Depends on |
|---|---|---|---|---|
| T09 | Implement Flex lexer and token tests | Person A | P1 | T05, T06 |
| T10 | Implement Bison parser and syntax-error tests | Person A | P1 | T09 |
| T11 | Implement AST node types and ownership rules | Person A | P1 | T06, T10 |
| T12 | Implement symbol table and nested scopes | Person A | P1 | T11 |
| T13 | Implement semantic analysis and diagnostics | Person A | P1 | T12 |
| T14 | Implement LLVM IR generation for functions, expressions, and variables | Person A | P1 | T02, T11, T13 |
| T15 | Implement LLVM IR control-flow lowering for if/else, while, and return | Person A | P1 | T14 |
| T16 | Add LLVM IR verification and clear error reporting | Person A | P1 | T14 |
| T17 | Implement compiler CLI and fixed-pipeline baseline mode | Shared; accountable Person A | P1 | T03, T14, T16 |
| T18 | Add end-to-end compiler smoke tests and expected outputs | Shared; accountable Person A | P1 | T15, T17 |

## Milestone M2 — Optimization Selection and Dataset (Weeks 7–10)

| ID | Issue title | Owner | Priority | Depends on |
|---|---|---|---|---|
| T19 | Configure safe O1/O2/O3 candidate pipelines | Person B | P1 | T02, T17 |
| T20 | Define versioned LLVM IR feature schema | Person B | P1 | T14 |
| T21 | Implement deterministic IR feature extractor | Person B | P1 | T20 |
| T22 | Define compiler-to-Python selector input/output contract | Shared; accountable Person B | P1 | T20 |
| T23 | Build benchmark corpus and expected-output manifests | Shared; accountable Person A | P1 | T18 |
| T24 | Implement benchmark runner and environment metadata capture | Person B | P1 | T19, T23 |
| T25 | Add repeated timing, warm-up, correctness, and binary-size measurement | Person B | P1 | T24 |
| T26 | Collect initial pipeline dataset and run data-quality checks | Person B | P1 | T21, T25 |
| T27 | Implement ML training and held-out evaluation scripts | Person B | P1 | T26 |
| T28 | Implement ML inference, candidate validation, and safe fallback | Person B | P1 | T22, T27 |
| T29 | Integrate `--ml-guided` mode with compiler driver | Shared; accountable Person A | P1 | T17, T21, T28 |

## Milestone M3 — Evaluation and Final Deliverables (Weeks 11–12)

| ID | Issue title | Owner | Priority | Depends on |
|---|---|---|---|---|
| T30 | Run full correctness regression across configured pipelines | Shared; accountable Person A | P1 | T18, T19, T29 |
| T31 | Compare ML selection with fixed O2 and O3 baselines | Person B | P1 | T26, T29 |
| T32 | Implement equal-budget random-search comparison | Person B | P1 | T24, T26 |
| T33 | Evaluate unseen programs and prevent train/test leakage | Person B | P1 | T26, T27 |
| T34 | Analyze speedup, selection regret, overhead, binary size, and variance | Person B | P1 | T31, T32, T33 |
| T35 | Complete related-work review and state the supported research contribution | Shared; accountable Person A | P1 | T01; ongoing throughout |
| T36 | Write final report, limitations, and reproducibility appendix | Shared; accountable Person A | P1 | T30, T34, T35 |
| T37 | Prepare final presentation and reproducible demo | Shared; accountable Person B | P1 | T30, T34, T36 |
| T38 | Final clean-clone verification, release tag, and handoff | Shared; accountable Person B | P1 | T36, T37 |
| T39 | Optional: test additional curated pass pipelines or ablation study | Person B | P2 | T31, T34 |
| T40 | Optional: compare a second model or analyze feature importance | Person B | P2 | T27, T34 |

## 14.1 Issue body template

Use this structure for every issue:

```markdown
## Objective
What concrete result should this task produce?

## Owner
- Accountable role: Person A / Person B
- Collaborator(s): if applicable

## Planned window
Week N / Milestone Mx

## Dependencies
- Blocked by: #...
- Blocks: #...

## Acceptance criteria
- [ ] ...
- [ ] ...
- [ ] ...

## Implementation notes
Relevant files, interfaces, constraints, and links to `docs/project-spec.md`.

## Definition of done
Tests pass, documentation is updated, the change is reviewed, and the acceptance criteria are demonstrated.
```

## 14.2 Board setup and issue ordering

- Create one issue per T01–T40. Do not merge unrelated tasks merely to reduce the issue count.
- Use the issue titles above; prefixing titles with `[T01]` through `[T40]` is recommended to make timeline references unambiguous.
- Create the milestone for each issue according to the tables.
- Set initial status to `Backlog`; mark only immediately actionable, unblocked tasks as `Ready`.
- Link dependencies after issue creation using the actual issue numbers.
- Keep T39 and T40 in `P2` and do not allow them to delay the core path.
- Assign tasks only after verifying the two GitHub usernames. For shared tasks, select one accountable owner and mention the other person as collaborator in the body.
- If GitHub Projects fields cannot be created by the available CLI/API, preserve milestone/labels/assignee on the issues and report the unsupported field honestly.

---

# 15. Updated Codex execution instructions

When executing the prompt in Section 12, treat Sections 13 and 14 as authoritative for timeline and issue creation.

In addition to the earlier instructions:

1. Create all 40 issues listed in Section 14, not the earlier 27-issue list in Section 9. The newer T01–T40 list supersedes the earlier backlog.
2. Create the four milestones with the planned weeks in their descriptions:
   - M0: Week 1
   - M1: Weeks 2–6
   - M2: Weeks 7–10
   - M3: Weeks 11–12
3. Include the relative week and task ID in each issue body or title.
4. Add dependency links only after referenced issues exist; validate every link.
5. Populate the board fields `Status`, `Priority`, `Owner / Assignee`, `Milestone`, and `Area` when supported.
6. Start all issues in `Backlog`, then move only unblocked, immediately actionable work to `Ready`.
7. Verify issue counts, milestone distribution, labels, assignees, and board membership after creation. If GitHub imposes a limit or permission failure, stop and report exactly which records were created and which were not.
8. Do not invent calendar dates. Ask for the real project start date and final deadline if calendar scheduling is required. Until supplied, use relative weeks.
9. Keep the two-week kickoff plan as the first sprint inside the 12-week schedule, not as the complete project plan.
10. In the final summary, report the issue count and actual issue URLs, the project-board URL, owner split, build/test results, and any blocked operations.

