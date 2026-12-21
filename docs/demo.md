# OptiLearn demo

## 1. The question

Can a compiler select a useful LLVM optimization level for a new OptiLang
program from static IR features? Use the pipeline diagram in
[the architecture](architecture.md) to show where selection happens.

## 2. Fixed compilation

Build and run the tests using the [setup instructions](development-setup.md).
Compile the sum example and show the semantic result and its POSIX status.

```bash
build/dev/optilearn compile benchmarks/sources/sum.opt --pipeline O2 --emit-exe build/sum
build/sum
echo "$?"  # 186, from an OptiLang return of 5050
build/dev/optilearn features benchmarks/sources/sum.opt
```

## 3. Model selection and fallback

Train a model with the [reproduction commands](experiment-protocol.md). Show
the structured report with the model version, selected pipeline and timings.

```bash
build/dev/optilearn compile benchmarks/sources/sum.opt --ml-guided \
  --model ml/models/model.json --emit-exe build/sum-ml --report
build/sum-ml
echo "$?"

build/dev/optilearn compile benchmarks/sources/sum.opt --ml-guided \
  --model ml/models/missing.json --emit-exe build/sum-fallback --report
```

The second compile reports a missing model and uses O2. If Clang is absent,
show verified IR using `--emit-ir -` and restore the pinned backend from setup
before demonstrating an executable.

## 4. Results

Use the [generated evaluation table](held-out-results.md). Compare workload
latency, candidate choice and selector overhead. Both held-out examples chose
O2. The model added about 35 ms per compile, and the experiment provided no
reliable runtime gain over fixed O2. Limit conclusions to this host and corpus.

## 5. Conway's Game of Life

The [OptiLang source](../examples/game_of_life.opt) starts with a glider in a
10x10 grid. It treats cells beyond the grid as dead and prints generations 0
through 5. `print_char` writes one ASCII character without adding a newline.

From the repository root in WSL Ubuntu, build the compiler, compile the actual
OptiLang source to a native executable, and run it:

```bash
./scripts/build.sh
build/dev/optilearn compile examples/game_of_life.opt --pipeline O2 \
  --emit-exe build/game_of_life
build/game_of_life
```

The source prints a `G0` through `G5` label followed by ten rows of `O` and `.`
for each generation. Each row contains ten cells. To check the frontend alone,
use `build/dev/optilearn check examples/game_of_life.opt`.
