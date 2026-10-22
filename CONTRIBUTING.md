# Contributing

Use stable `main` and short feature branches such as `t09-lexer`. Open a PR for
substantial work, link its task, and request the other teammate's review. Keep
changes small; do not merge before build, CTest, Python, and formatting checks pass.
Run the commands in `docs/development-setup.md` and `docs/testing.md`.

Use C++17, explicit ownership, two-space LLVM formatting, useful warnings, and
location-aware diagnostics. Python uses four spaces and pinned dependencies.
Generate Flex/Bison output under the build directory. Never commit generated
models, data, binaries, credentials, or benchmark output. Every bug fix should
include a behavioral regression test when practical.

Review the board twice weekly and record evidence and next actions at the end of
each relative week. Person A owns frontend/correctness; Person B owns tooling,
ML, and evaluation. Shared tasks retain one accountable owner. Verified mapping: Person A is `Ahmedvini`, Person B is `Habibamohamed2006`.
Person B currently lacks repository assignment eligibility. CODEOWNERS is deferred
until both teammates have verified write access; the team split still governs work.

No software license has been selected. Do not add one or assume redistribution
rights without the authors' decision.
