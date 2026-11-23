# Testing

Run `./scripts/build.sh` and `./scripts/run_tests.sh` after installing the
[pinned toolchains](development-setup.md). CTest fails if no tests are discovered.

- `lexer_contract` checks keywords, comments, byte and line locations, literal
  limits and lexical errors.
- `frontend_contract` checks precedence, nearest `else`, AST shape and ownership,
  declaration order, shadowing and locations for invalid programs.
- `llvm_api_smoke` exercises compiler verification and optimization with all three
  candidate pipelines and an intentionally unterminated block.
- `driver_contract` compiles and executes programs across O1, O2 and O3. It covers
  recursion, nested loop control and scope, integer wraparound and division traps, along with
  CLI errors, invalid inputs, absent tools and atomic output. It also checks
  feature counts, the runtime allowlist, native/Python prediction agreement and
  O2 fallback after
  malformed, oversized, incompatible or timed-out responses.
- Pytest checks dataset contracts, group split checks, input failures, timing
  aggregation and GitHub roadmap tooling.

Benchmark correctness is checked independently for every warm-up and timed call.
Performance thresholds are excluded from regression assertions. See the
[experiment protocol](experiment-protocol.md) for measurement commands.

```bash
git ls-files -z '*.c' '*.cpp' '*.hpp' | xargs -0 -r clang-format-18 --dry-run --Werror
.venv/bin/python -m compileall -q benchmarks ml scripts tests
```
