# Expanded benchmark evaluation

The [expanded manifest](../benchmarks/manifest.expanded.json) contains 20
families and two inputs per source, for 40 workloads. It adds ten families
covering searches, counting problems, matrix arithmetic and sequence analysis.
The seed 2027 split reserves four families absent from the original corpus.
They are `circle_points`, `integer_root`, `prime_count` and `triangle_count`. The
other families contribute 12 training and four validation groups. Inputs from
the same source stay together.

## Measurements

The experiment ran at revision `f90f8780c5507e223516251f626642b38522f1c8` on
an Intel Core i5-11400H pinned to CPU 0 with LLVM 18.1.3. All 120 candidate rows
passed independent output checks. Each candidate received one warm-up and
15 timed workload calls. The held-out run checked all 32 workload and mode
combinations across fixed O1, O2, O3 and the frozen ML policy.

| Held-out family | ML pipeline at both input sizes | Small input O2/ML | Large input O2/ML |
|---|---|---:|---:|
| Circle points | O3 | 1.005× | 0.997× |
| Integer root | O1 | 1.005× | 0.988× |
| Prime count | O3 | 0.991× | 1.006× |
| Triangle count | O3 | 0.989× | 0.919× |

Family-weighted geometric mean workload speedup was **0.987× versus O2** and
**1.003× versus O3**. The experiment provides no reliable runtime gain over
either baseline. The model uses static IR counts, so it chooses the same
pipeline for both inputs to a program. Four independent holdout families on
one host provide limited evidence about generalization.

For selector timing, both backends compiled the same 20 sources to IR
with the same expanded model, three times per source and backend. Run order
alternated by repetition. Median selection took **0.170 ms in C++** and
**35.216 ms through Python**, including model loading and validation. Both
backends agreed on the pipeline and predicted duration within relative
tolerance `1e-12`. An additional pair per source with the original model
also agreed.

| Artifact | SHA-256 |
|---|---|
| Raw collection | `5cf7027834bad29c543b2604519212cb878a41337390b4bffac506bebf2bf93e` |
| Held-out evaluation | `a0619d72c9915a5807b7177c56076bbc1180a8ae19bfaf44191b2f8205177d82` |
| Selector comparison | `9a300408d485a5dccc7d403b62b0bd167c3f618d2fb3adf1924ea1b0c4f9b9a2` |

The run used Ridge alpha 100 and model version
`5eced9d9c808a97a072a935b5792aa0a069cc69472d027b2d8f645609c01aa1e`.

## Reproduce the expanded run

Install the pinned tools and Python packages from the
[development setup](development-setup.md), then run these commands from the
repository root on Linux.

```bash
cmake --preset release
cmake --build --preset release
optilearn_core=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
optilearn_manifest=benchmarks/manifest.expanded.json
taskset -c "$optilearn_core" .venv/bin/python -m benchmarks.measure \
  --driver build/release/optilearn --manifest "$optilearn_manifest" \
  --seed 2027 --output data/expanded/run/raw.json
.venv/bin/python -m ml.dataset --manifest "$optilearn_manifest" \
  --raw data/expanded/run/raw.json --output data/expanded/run/split
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.train \
  --dataset data/expanded/run/split --output ml/models/expanded.json
taskset -c "$optilearn_core" .venv/bin/python -m benchmarks.evaluate \
  --driver build/release/optilearn --manifest "$optilearn_manifest" \
  --dataset data/expanded/run/split --model ml/models/expanded.json \
  --output data/expanded/run/evaluation.json --report results/expanded-evaluation.md
```

Compare `selector_ns` for the same compile command with the default selector
and with the explicit Python selector.

```bash
build/release/optilearn compile benchmarks/sources/prime_count.opt \
  --ml-guided --model ml/models/expanded.json --report --emit-ir -
build/release/optilearn compile benchmarks/sources/prime_count.opt \
  --ml-guided --model ml/models/expanded.json --selector ml/selector.py --report --emit-ir -
```
