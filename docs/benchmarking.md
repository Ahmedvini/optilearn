# Measurement plan (pre-implementation)

T23–T26 implement this plan after T18's executable correctness gate. No harness,
dataset, runtime results or speedup measurements currently exist.

Each manifest will identify source hash, program ID/family, workload/input,
expected stdout/process status, full semantic result strategy, time limit,
measurement mode and repetition count. Validate expected results independently.
A return value from `main` is truncated by POSIX; use a documented wrapper for full
32-bit semantic results when needed. Reject timings from incorrect executables.

Initial proposed protocol: Release compiler build, one untimed warm-up then 15
measured process executions per candidate, subject to a pre-registered calibration
on training/validation programs. Record all raw runs with `perf_counter_ns` monotonic
elapsed time, aggregate median and IQR, and distinguish launch overhead. If workload
is too short or optimized to a constant, redesign before freezing the corpus;
prefer parameterized/runtime-input workload and observable checksum. Do not pick
repetitions or workloads by looking at held-out policy performance.

Shuffle/interleave candidate order using recorded seed 2026, avoid simultaneous
loads, and record CPU model, core affinity, governor/turbo policy, memory, OS/kernel,
compiler/library versions, build flags, git SHA, candidate hash, commands, workload,
timeouts, seeds and timestamps. Capture binaries' filesystem byte sizes consistently;
record whether stripping applies. Separate compiler wall time, optimization-only
time, selector process time, model inference time and program runtime. Store
failed commands, stdout/stderr, correctness status, and missing values with reasons.

Draft normalized output: run metadata plus one raw row per
`(program_id, pipeline_id, repetition_id)`, schema version, family, feature schema,
compile_time_ms, runtime_ns, binary_size_bytes, correctness_passed, environment ID.
Derived summaries add runtime_median_ns/IQR and preserve source-run IDs. T26 validates
units, missing fields, duplicates, positive durations, matching versions and splits;
never substitute zeros for failed timing or missing data. Exclude invalid results
from training while reporting failure counts. Archive raw data outside Git with
hash manifests; preserve scripts and small derived summaries for reproducibility.
