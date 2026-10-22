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

Tasks are open to any contributor with repository access. Start with an unassigned,
dependency-ready task, assign yourself when you start work, and move it to
In Progress. Coordinate before taking over someone else's claimed task. Request
another contributor's review and release your assignment if you stop working on it.
No task is automatically assigned by person, role, or specialization.

Review the board twice weekly and record evidence and next actions at the end of
each relative week. Person A/B labels in the original specification are historical
planning guidance, not ownership restrictions. The user's self-assignment policy
supersedes that allocation. GitHub permissions still apply to this private repository.

No software license has been selected. Do not add one or assume redistribution
rights without the authors' decision.
