# Testing

Run `./scripts/build.sh`, create the Python environment from the setup document,
then `./scripts/run_tests.sh`. CTest must find tests; an empty suite is an error.

Current behavioral coverage:

- CTest `driver_contract`: four Python unittest cases exercise C++ help/version,
  invalid arguments (status 2), missing files, and explicit not-implemented compile
  failure (status 1) without output artifacts, including paths containing spaces.
- CTest `llvm_api_smoke`: constructs IR through LLVM C++ APIs, verifies it, runs
  each O1/O2/O3 pipeline, checks return 42 and elimination of memory instructions,
  rejects an unknown pass, and checks missing-terminator verifier diagnostics.
  This is a hand-built IR fixture, not a source-to-IR compiler test or benchmark.
- Pytest `tests/unit/test_backlog.py`: checks the Section 14 transfer, real dependency-number rendering, and rejection of duplicate IDs, altered priorities/owners/dependencies/weeks, missing criteria, and safe refusal to overwrite later human issue edits while preserving checkbox progress.
- Pytest `ml/tests`: checks the draft allowlist, IDs, exact LLVM version and O2
  fallback. No training or inference tests exist before those components do.

CI additionally checks C++ formatting and Python syntax. Local formatting:

```bash
git ls-files -z '*.cpp' '*.hpp' | xargs -0 -r clang-format-18 --dry-run --Werror
.venv/bin/python -m compileall -q ml scripts tests
```

Upcoming tests are attached to their task rather than empty test directories:
T09 tokens/comments/locations/errors; T10 precedence/malformed syntax; T11 AST
ownership/shape; T12/T13 scopes/types/returns/negative diagnostics; T14–T16 IR
structure and verifier; T18 executable outputs/statuses and no artifacts on failure;
T19 invalid allowlist/tool failure; T20–T22 deterministic features/protocol; T24/T25
harness correctness, timeout, measurement units, and malformed results; T27–T29
schema compatibility, invalid candidates, model timeout/missing model and safe
fallback; T30 regressions across every configured pipeline. Add a regression for
every meaningful discovered defect. Compilation success alone does not prove
correctness; compare expected observable behavior and diagnostics.

Strict configure should reject installed bison++ (unless an explicit GNU Bison is
selected). Test both detection failure and the local extracted generator. An LLVM
version mismatch must fail clearly. Keep test fixtures separate from research data.
