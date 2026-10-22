# Architecture and initial contracts (draft, T06)

Only `src/driver/main.cpp` and test fixtures currently execute. This document
specifies interfaces to review before implementing modules; it does not claim
those interfaces exist in code.

```mermaid
flowchart LR
  Source --> Flex --> Bison --> AST --> Semantic --> IR
  IR --> Verify --> Features --> Selector --> Optimize --> VerifyAfter[Verify]
  VerifyAfter --> Backend --> Executable --> Correctness --> Measurements
  Model[Python model] --> Selector
```

Person A owns language, frontend, AST, semantic analysis, IR, driver, correctness.
Person B owns build, candidates, features, model, harness, dataset, evaluation.
Shared contracts are reviewed at Weeks 1, 3, 6, 7, and 10.

Use `include/optilearn/` for public interfaces and corresponding `src/` modules
when needed. `SourcePosition` uses one-based line/column and zero-based byte offset;
`SourceRange` is half-open. Columns count bytes in an ASCII language. A compilation
session owns source storage, filenames, diagnostics, AST and LLVM objects. No
mutable global lexer state: keep scanner/parser contexts per invocation.

AST children use `std::unique_ptr`; non-owning resolved symbol references remain
valid for the semantic result's lifetime. Nodes include program, function,
parameter, block, declaration, assignment, if, while, return, call, unary and
binary expression, identifier, and integer literal. Each node retains a source
range. T10 may use a minimal parser semantic-value adapter; T11 finalizes owned
AST nodes after parser integration. This preserves T11's dependency on T10.

Parser returns AST or diagnostics. Semantic analysis returns resolved declarations,
types, and diagnostics; any error stops compilation. Symbol lookup walks lexical
parents, rejects duplicates within the current scope, and checks function arity.
Use structured diagnostics (severity, range, message) rendered as
`file:line:column: error: message`. Multiple errors must not lead to IR generation.

A code-generation session declares `LLVMContext` before the `Module` unique_ptr,
so destruction releases the module first. Lower only semantically valid ASTs with
LLVM C++ APIs. Use allocas initially, promote via LLVM passes later; check every
block terminator and LLVM verifier diagnostics. Verify before and after optimization.

LLVM 18.1.3 new pass manager uses registered loop/function/CGSCC/module analyses,
cross-registers proxies, and parses allowlisted pipelines with `PassBuilder`.
The API fixture verifies these exact operations. See
[LLVM's new pass manager documentation](https://releases.llvm.org/18.1.8/docs/NewPassManager.html)
for the LLVM 18 family; installed 18.1.3 headers and execution are the compatibility evidence.

`config/pipelines.json` is a draft allowlist: O1/O2/O3, fallback O2. T19 implements
runtime loading/validation. Bad user configuration is a hard error. Model absence,
timeout, invalid schema, nonfinite prediction, candidate mismatch, and dependency
or model version mismatch produce a diagnostic and O2 fallback. If the configured
O2 pipeline itself fails, abort. ML never suppresses frontend/verifier failures.

T20/T22 freeze features and JSON payloads before T21/T28 integration. Extract from
verified unoptimized IR at one documented stage. Invoke Python with argument arrays,
fixed protocol, timeout, bounded output, and checked status; never evaluate model
output as shell text. Record chosen candidate, model version, fallback reason and
separate process/inference timing. Fixed mode has no Python runtime dependency.

Backend initially uses matching `clang-18` on emitted LLVM IR for executable
linking (no external frontend for OptiLang). Keep paths as arguments, fail on tool
errors, write outputs atomically, and avoid replacing good artifacts after failure.
T17 coordinates stage selection and exit statuses; emit/ML options are deferred.

The harness accepts only correctness-passing executables, records failures and
metadata, and separates raw runs from aggregates. The model consumes validated
records and grouped splits; no test measurements influence training or tuning.
