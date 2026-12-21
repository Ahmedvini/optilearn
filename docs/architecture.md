# Compiler architecture

```mermaid
flowchart LR
  Source --> Flex --> Bison --> AST --> Semantic --> IR
  IR --> Verify --> Features --> Selector --> Optimize --> VerifyAfter[Verify]
  Verify --> Optimize
  Model[Trained Ridge JSON] --> Selector
  VerifyAfter --> Clang --> Executable --> Correctness --> Measurements
```

The reentrant Flex lexer and Bison C++ parser live in `grammar/`. Their generated
sources go in the CMake binary tree. Locations keep one-based line and column
numbers plus zero-based byte offsets. Ranges are half-open. The parser uses
Bison variant semantic values, moves child nodes into `std::unique_ptr`, and
publishes a program only after a successful parse. The grammar resolves dangling
`else` by precedence and fails generation if any conflicts remain.

All OptiLang values are `int`. Semantic analysis resolves functions before
checking bodies, resolves local names through nested scopes, and reports
duplicate or missing names, invalid calls and incomplete returns. Resolved
references point into the AST and remain valid through lowering. Diagnostics carry
a range and a message. Parse or semantic failure stops compilation.

The driver owns an LLVM context that outlives its module. Lowering uses i32
values, entry-block stack slots and explicit control-flow blocks. The LLVM trap
intrinsic guards invalid dynamic division and remainder. Other functions use
the `optilearn.` symbol prefix to avoid collisions with native library names.
LLVM verifies the module before feature extraction or optimization and again
after optimization. LLVM's new pass manager runs only the three validated
pipelines in `config/pipelines.json`.

In ML mode the driver extracts [versioned features](selector-protocol.md) from
the verified unoptimized module. It loads the canonical Ridge model and
scores the candidates in C++. The Python selector remains available through
an argument array and a bounded response pipe. The driver validates the model
or response and falls back to O2 if necessary. Fixed mode goes directly from
verification to optimization.

For executable output the compiler invokes Clang 18 with the optimized IR as
input and checks its exit status. It stages output near the destination and
publishes it by rename after successful generation. The benchmark harness links
the same optimized IR with an input and timing wrapper. This makes the workload
parameter depend on runtime input and exposes the full 32-bit result for checking.
