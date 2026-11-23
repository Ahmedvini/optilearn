# Array benchmark evaluation

The [array manifest](../benchmarks/manifest.arrays.json) adds sixteen workloads
across eight families to the expanded corpus. Each family uses a separate
source with two input sizes. Independent Python implementations check the
full signed integer output for every workload.

The split uses seed 7264, the first seed at or above 2028 that keeps all five
holdout families new and includes a new family in both training and validation.
The holdout families are binary search, linear probing, prefix sums, rotating
windows and selection sort. Edit distance goes to validation. Array reversal
and histograms go to training. The split and 5% prediction threshold were fixed
before collecting timings.

## Reproduce the run

Install the tools and Python packages from [development setup](development-setup.md).
Run from the repository root on Linux.

```bash
cmake --preset release
cmake --build --preset release
optilearn_core=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
optilearn_manifest=benchmarks/manifest.arrays.json
taskset -c "$optilearn_core" .venv/bin/python -m benchmarks.measure \
  --driver build/release/optilearn --manifest "$optilearn_manifest" \
  --seed 7264 --output data/arrays/run/raw.json
.venv/bin/python -m ml.dataset --manifest "$optilearn_manifest" \
  --raw data/arrays/run/raw.json --output data/arrays/run/split
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.train \
  --dataset data/arrays/run/split --output ml/models/arrays.json
taskset -c "$optilearn_core" .venv/bin/python -m benchmarks.evaluate \
  --driver build/release/optilearn --manifest "$optilearn_manifest" \
  --dataset data/arrays/run/split --model ml/models/arrays.json \
  --output data/arrays/run/evaluation.json --report results/array-evaluation.md
```
