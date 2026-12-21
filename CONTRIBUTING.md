# Contributing

OptiLearn is maintained individually. Use stable `main` and short feature
branches. Open a PR for substantial work, link its task, and review the diff and
acceptance evidence before merging. Wait for the build, CTest, Python and
formatting checks. See [development setup](docs/development-setup.md) and
[testing](docs/testing.md).

Use C++17, explicit ownership, two-space LLVM formatting, useful warnings, and
location-aware diagnostics. Python uses four spaces and pinned dependencies.
Generate Flex/Bison output under the build directory. Never commit generated
models, data, binaries, credentials, or benchmark output. Every bug fix should
include a behavioral regression test when practical.

Assign yourself when starting an issue. Record verified acceptance criteria and
outstanding work in the issue or its pull request.

No software license has been selected. Do not add one or assume redistribution
rights without the authors' decision.
