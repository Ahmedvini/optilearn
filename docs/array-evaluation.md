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

## Results

The run used LLVM 18.1.3 on an Intel Core i5-11400H pinned to CPU 0 at
revision `04a5c665062681915865c86a18bb91bd2e32c1f7`. Each workload and mode
had one warm-up and 15 timed calls. Independent output checks passed for all
168 fixed-candidate rows and all 40 held-out workload and mode combinations.
The frozen model used Ridge alpha 1.0. All ten ML selections ran natively
without fallback and median selector time was 0.285 ms.

| Held-out family | Predicted best | Predicted gain vs O2 | Selected | Small input O2/ML | Large input O2/ML |
|---|---|---:|---|---:|---:|
| Binary search | O3 | 3.01% | O2 | 1.005× | 1.009× |
| Linear probing | O2 | 0.00% | O2 | 0.872× | 0.974× |
| Prefix sums | O3 | 6.27% | O3 | 0.925× | 0.964× |
| Rotating window | O3 | 5.02% | O3 | 1.000× | 0.999× |
| Selection sort | O3 | 1.76% | O2 | 0.948× | 1.003× |

The threshold kept O2 on four workloads with small predicted gains. O2 was
already predicted fastest on two more. The family-weighted geometric mean
from separate execution measurements was **0.969× versus fixed O2** and
**1.000× versus fixed O3**. The fixed-pipeline timings let us estimate both
policies from the same samples. Always choosing the lowest prediction
produced 0.982× versus O2, and applying the threshold produced 0.988×.
Prefix sums selected O3 even though its measured median exceeded O2 at both
input sizes. The results show no runtime improvement over fixed O2 on this
holdout. Separate runs of the same pipeline showed timing variation. Both
input sizes share the same IR features, and the five families were tested on
one host.

| Artifact | SHA-256 |
|---|---|
| Raw collection | `05c7fb3c9f7d5c94fad5dc565dd0676c935e2da28c2b208036e549a41ba952d1` |
| Dataset index | `5b6bc075cf428553a700ab6d70ae3154f5094b5182140016ad3eb61e4dc0d649` |
| Held-out evaluation | `f014c0ccae6181ecb26b633e45ce799eb36f8b6f5663256c694aa8fea357dae7` |
| Frozen model file | `8907e3c6b1ec87d2c9e4e75f8e7d9913751f6dd6712d654de8000ec1b017ad59` |

The model version is
`4d37a82c1208d23af0082172661091380ef2ee2fcdab00d320c2d69d8772b8ed`.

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
