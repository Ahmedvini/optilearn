# OptiLearn technical report

## Problem and implementation

OptiLearn asks whether static features from an OptiLang program's LLVM IR can
choose a faster optimization pipeline for an unseen program. The compiler
parses a compact C-like grammar, resolves symbols and validates integer
operations, then emits and verifies LLVM IR. The selector can choose among
O1, O2 and O3. The compiler verifies optimized IR before emitting an executable.
A missing model, invalid response or timeout selects fixed O2. See the
[architecture](architecture.md) and [related work](related-work.md).

## Evaluation

All 30 program/candidate rows across ten families passed the workload reference
check. The dataset included 480 executions, of which 450 were timed. We assigned
six families to training, two to validation and two to holdout using seed 2026.
Training fit a Ridge model to log runtime and chose the penalty by mean
validation regret. The fitted model and preprocessor were frozen before the
held-out policy run. The holdout measured eight program/mode pairs and 120
timed executions, with an additional warm-up for each pair.

The selector picked O2 for both held-out programs. Its median observed workload
times were 2.988 ms and 2.991 ms. Fixed O2 measured 2.983 ms and 3.034 ms.
Identical pipeline choices mean these differences do not establish an ML
performance gain. The selector added 34.8–35.2 ms of subprocess time per
compilation, including roughly 0.05 ms of prediction time. The linked runner
size was 16,328 bytes in each fixed O2, fixed O3 and ML case. See the
[generated results and policy comparison](held-out-results.md).

## Limitations

OptiLang benchmarks cover small integer kernels and one input per family.
The result depends on one host, one LLVM version and a three-candidate set.
Within-family samples show process and host variance. Two held-out families
provide little evidence about generalization. The experiment times each
compiler/linker invocation once per pair, so compile and link timings describe
that run. The ELF wrapper contributes to binary size. Fixed O2 remains a
sensible default for this implementation and corpus.

## Reproduction

Build the pinned compiler, validate the executable regression suite, collect
candidate data, materialize the split, train, then run the held-out evaluator
using the frozen model. Keep the raw records, split and model to audit the
checked-in artifact hashes. Full commands, units and dataset layout appear in
the [experiment protocol](experiment-protocol.md). The [demo](demo.md) gives a
short end-to-end presentation. The [v0.1.0 release handoff](https://github.com/Ahmedvini/optilearn/releases/tag/v0.1.0)
records the clean-clone verification and reproduction artifacts.
