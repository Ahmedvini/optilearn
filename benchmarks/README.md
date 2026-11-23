# Benchmark corpus

The [original manifest](manifest.json) has ten algorithm families. The
[expanded manifest](manifest.expanded.json) has 20 families with two input
sizes each and full 32-bit expected results. The independent Python [references](reference.py)
check those outcomes. The ELF wrapper reads the input from the command line
and measures the OptiLang workload inside the process. `sources/sum.opt` is a
separate compiler smoke test.

Follow the [experiment protocol](../docs/experiment-protocol.md) to collect
data, train and evaluate. The harness publishes raw commands, timings and
failures as JSON and excludes incorrect workloads from training and comparisons.

See the [expanded evaluation](../docs/expanded-evaluation.md) for the fresh
family split and reproduction commands.
