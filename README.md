# OptiLearn

OptiLearn compiles a small C-like language to native executables through LLVM 18.
It can use a trained model to select among LLVM's O1, O2 and O3 pipelines. Fixed
compilation requires no Python runtime. ML mode falls back to O2 if it cannot
load the model or obtain a valid prediction.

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

The [experiment protocol](docs/experiment-protocol.md) covers the Release build
and held-out comparison. The [initial evaluation](docs/held-out-results.md) found
that the model selected O2 on both held-out workloads and added selector overhead.
The [report](docs/report.md) explains what the results support.

Track tasks in the [GitHub issues](https://github.com/Ahmedvini/optilearn/issues)
and [roadmap](docs/roadmap.md). See [contributing](CONTRIBUTING.md) for review and
[testing](docs/testing.md) for validation. Repository licensing is undecided.
