# Benchmark status

`sum.opt` is a language design fixture for T18/T23, not a measured benchmark.
Its language-level return value is 5050. On POSIX, an executable returning this
from `main` exposes only the low eight bits (186) as process status. It prints
nothing. Do not mistake process status for the full integer result.

T23 will define manifests with separate expected stdout, process status, and
semantic results using an execution wrapper where necessary. T24/T25 implement
the harness; none exists yet. No benchmark results have been collected.
See [the measurement plan](../docs/benchmarking.md).
