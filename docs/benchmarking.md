# Measurement records

The corpus manifest records source path, program and family IDs, one runtime
input, and the expected full signed result. The collector adds the SHA-256 of
each source and checks the results with independent Python reference functions.

One raw collection row represents one program and candidate. It includes the
feature record, compiler/linker argument arrays and elapsed times, driver
telemetry, binary bytes and a list of executions. Each execution records its
warm-up status, exit code, output, wall time and timed workload duration in
nanoseconds. Any incorrect or failed execution invalidates the entire
program/candidate row. Warm-up latency is excluded from the runtime median and
interquartile range.

The derived dataset records the median, interquartile range, observed range,
repetition count, candidate and features. Its index stores hashes and family
membership for all three partitions. Keep raw and derived files together to
audit the statistics and reproduce the split. The evaluator writes fresh raw
held-out runs alongside the policy comparison, including binary size and
compilation, link, optimization, inference and selection costs.

See the [experiment protocol](experiment-protocol.md) for commands and the
[initial results](held-out-results.md) for this protocol's first measured run.
