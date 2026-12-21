# Reproducing the experiment

These commands use the original corpus. The
[expanded evaluation](expanded-evaluation.md) has its own manifest and seed.

Use one Linux host and the [pinned toolchain](development-setup.md). Build the
compiler in Release mode. When using the locally extracted GNU Bison, configure
with its explicit `BISON_EXECUTABLE` and leave `BISON_PKGDATADIR` set for the build.

```bash
cmake --preset release
cmake --build --preset release
python3 -m venv .venv
.venv/bin/python -m pip install -r ml/requirements.txt
optilearn_measure_core=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
taskset -c "$optilearn_measure_core" .venv/bin/python -m benchmarks.measure \
  --driver build/release/optilearn --output data/release/raw.json
.venv/bin/python -m ml.dataset --raw data/release/raw.json --output data/release/split
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.train \
  --dataset data/release/split --output ml/models/model.json
taskset -c "$optilearn_measure_core" .venv/bin/python -m benchmarks.evaluate \
  --driver build/release/optilearn --dataset data/release/split \
  --model ml/models/model.json --output data/release/evaluation.json \
  --report results/evaluation.md
```

The manifest supplies one runtime input per program. The collector checks every
expected output with an independent Python reference and links an ELF wrapper
that calls the OptiLang workload with the provided input. Workload time uses
`CLOCK_MONOTONIC` inside the process. Outer process time uses `perf_counter_ns`.
Run one warm-up and 15 measured executions per candidate by default. Candidate
compilations and repetitions are interleaved in seeded order. Raw files include
commands, absolute timings, correctness outcomes and host/toolchain hashes.

Seed 2026 splits the ten program families into six training, two validation and
two holdout families. The validator checks all 30 candidate rows, units, duplicates,
timed outputs and raw-derived consistency. The training script opens only the
training and validation partitions. Standardization fits on training only, and
validation mean candidate regret chooses the Ridge penalty. The model uses
log-runtime targets and candidate interactions with log-transformed static
feature counts. Store the resulting index and model before running the holdout.

The evaluator runs fixed O1/O2/O3 and the frozen ML policy for each held-out
program. O2 and O3 are baselines and all three fixed pipelines define the
candidate-set reference. The random comparison draws one candidate per program
for each of seeds 2026–2055 and charges that candidate's isolated compile and
link time. Its measurements reuse the matching fixed-candidate run, preserving
a one-candidate budget. Speedup divides baseline median workload time by policy
median workload time. Candidate regret divides the selected fixed-candidate
median by the fastest fixed-candidate median and subtracts one. The evaluation
records optimization time, selector process time, model inference time and
linked binary bytes separately.

Archive `data/release/` and `ml/models/model.json` outside Git for a run.
Machine noise can change runtimes, model parameters and the selected candidate
across reruns. The [checked-in summary](held-out-results.md) records one measured
run. Keep final test outcomes out of any tuning on the same split.
