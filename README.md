# OptiLearn

A research prototype for compiling OptiLang, a small C-like language, to LLVM IR
and learning to choose among controlled LLVM optimization pipelines.

**Status:** foundation only. The C++ CLI supports `--help` and `--version`;
`compile SOURCE` fails explicitly. Lexer, parser, semantic analysis, source-to-IR,
executable generation, ML selection, and benchmark measurements are not implemented.
No OptiLang features are implemented yet. No performance claims are made.

Research question: can a lightweight IR-feature model select a pipeline for
unseen programs that improves on fixed O2/O3 after accounting for inference,
compilation, and search costs? The contribution remains provisional pending
[related-work review](docs/related-work.md).

Planned flow: Flex → Bison/custom AST → semantic analysis → LLVM IR/verifier →
fixed or validated ML selector → LLVM optimization/backend → correctness and timing.
The [architecture](docs/architecture.md) defines boundaries and safe O2 fallback.

Prerequisites: C++17 / GCC 13, LLVM/Clang 18.1.3, CMake ≥3.24, GNU Make,
Flex ≥2.6, GNU Bison ≥3.8, and Python 3.12. See
[verified setup and local blockers](docs/development-setup.md).

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r ml/requirements.txt
./scripts/build.sh
./scripts/run_tests.sh
build/dev/optilearn --help
build/dev/optilearn --version
```

The scaffold warns if GNU Bison is missing; CI requires frontend tools explicitly.
CTest exercises CLI behavior and the LLVM C++ API with O1/O2/O3. Python checks
candidate configuration. These checks do not prove a compiler exists.

Planned language example (currently rejected with “not implemented”):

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

After T18/T29, the target CLI is:

```text
optilearn compile benchmarks/sources/sum.opt --pipeline O2 --emit-exe build/sum
optilearn compile benchmarks/sources/sum.opt --ml-guided --emit-exe build/sum
```

These compile options are a design target, not working commands. Language v1 is a
[draft](docs/language-spec.md). See the [12-week roadmap](docs/roadmap.md),
[testing](docs/testing.md), [experiment protocol](docs/experiment-protocol.md),
[contribution rules](CONTRIBUTING.md), and [requirements questions](docs/requirements.md).
The authoritative [specification](docs/project-spec.md), Sections 13–15, supersedes
the earlier 27-task backlog and compressed kickoff schedule.

Only purposeful files/directories are created; grammar and other modules arrive
with their implementation tasks. License and instructor constraints remain unresolved. Tasks are open to any contributor with repository access: assign yourself when you start working on one.

Repository: [Ahmedvini/optilearn](https://github.com/Ahmedvini/optilearn) (private).
The 40 task issues and four milestones are linked from the roadmap. See
[GitHub setup and access notes](docs/github-setup.md) for board configuration,
self-assignment policy, and remaining manual steps.

GitHub currently confirms 40 issue-side project links, while the project's item
listing reports zero. Board visibility verification remains blocked; the setup
notes contain exact API evidence and manual resolution steps.
