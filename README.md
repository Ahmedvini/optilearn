# OptiLearn

OptiLearn compiles a small C-like language to native executables through LLVM 18.
OptiLang supports loops, bounds-checked integer arrays and signed integer I/O.
The compiler evaluates a trained Ridge model directly in C++. It selects O1
or O3 when the model predicts at least a 5% runtime reduction versus O2. It
uses O2 for smaller predicted gains or if selection fails.

Read the [language specification](docs/language-spec.md), [project scope](docs/requirements.md),
and [architecture](docs/architecture.md).

## Build and compile

Use Linux with C++17, LLVM and Clang 18.1.3, Flex 2.6+, GNU Bison 3.8+, CMake 3.24+,
and GNU Make. Python 3.12 is required to run tests, collect measurements or train
a model. See [development setup](docs/development-setup.md) for exact packages and
the local workaround when `bison` points to bison++.

```bash
./scripts/build.sh
build/dev/optilearn compile benchmarks/sources/sum.opt --pipeline O2 --emit-exe build/sum
build/sum
echo "$?"  # 186, the low eight bits of 5050
build/dev/optilearn features benchmarks/sources/sum.opt
```

`compile` defaults to O2 and writes LLVM IR to stdout unless you select
`--emit-ir PATH` or `--emit-exe PATH`. Use `--report` for pipeline and timing
metadata on stderr.

`optilearn check SOURCE` runs just the frontend and prints source errors.
Use `optilearn check --format json -` to check source from stdin and read a
versioned diagnostics object. Editor setup and packaging instructions are in
the [OptiLearn VS Code extension guide](editors/vscode/README.md).

The fixed, five-step OptiLang [Game of Life demo](docs/demo.md#5-conways-game-of-life)
prints six ASCII grids using `print_char`.

## Install or package on Linux

```bash
cmake --preset release
cmake --build --preset release
cmake --install build/release --prefix "$PWD/build/install"
cpack --config build/release/CPackConfig.cmake -B "$PWD/build/packages"
build/install/bin/optilearn compile benchmarks/sources/sum.opt --emit-exe build/sum
```

Move the install directory or extract the tarball anywhere on a compatible
Linux host. Keep the directory layout intact so the compiler can find the
pipeline configuration, I/O runtime and Python compatibility selector. Native
executable emission requires `clang-18` on PATH. Pass a trained model with
`--model PATH` when using ML selection from an install.

This example reads, doubles and prints a signed integer.

```c
int main() {
  int values[2];
  values[0] = read_int();
  values[1] = values[0] * 2;
  print_int(values[1]);
  return 0;
}
```

## Train and use the model

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r ml/requirements.txt
./scripts/run_tests.sh
.venv/bin/python -m benchmarks.measure --driver build/dev/optilearn --output data/run/raw.json
.venv/bin/python -m ml.dataset --raw data/run/raw.json --output data/run/split
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.train --dataset data/run/split --output ml/models/model.json
build/dev/optilearn compile benchmarks/sources/sum.opt --ml-guided \
  --model ml/models/model.json --emit-exe build/sum-ml --report
```

The [array benchmark evaluation](docs/array-evaluation.md) covers 56 workloads
across 28 families and evaluates the 5% policy on five new array families.
The earlier [expanded evaluation](docs/expanded-evaluation.md) measured
0.170 ms median native selector overhead. See the
[initial experiment](docs/experiment-protocol.md) and [report](docs/report.md)
for the original corpus and results.

Track tasks in the [GitHub issues](https://github.com/Ahmedvini/optilearn/issues)
and [roadmap](docs/roadmap.md). See [contributing](CONTRIBUTING.md) for review and
[testing](docs/testing.md) for validation. Repository licensing is undecided.
