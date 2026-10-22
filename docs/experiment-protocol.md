# Experimental protocol draft

Freeze and version this plan with T20/T22/T26 before final collection/evaluation.
The following are proposed decisions, not measured outcomes or frozen interfaces.

Question: on held-out OptiLang programs/families, does a small IR-feature policy
select a correctness-preserving candidate that improves runtime against O2/O3,
accounting for total selection/compile overhead? Hypothesis: features may predict
useful candidate differences; a null or negative outcome is valid. The implementation
contribution is the reproducible compiler/selector framework; research novelty is
unresolved pending T35 and [prior work](related-work.md).

Candidates: allowlisted O1/O2/O3, LLVM 18.1.3, fallback O2. Additional candidates
(T39) and models/ablations (T40) are P2 and cannot block core evaluation. Each
candidate must pass correctness per program before being eligible for its oracle.

Feature draft v1: from verified unoptimized IR, count defined functions (excluding
extern declarations), basic blocks in definitions, all instructions, branch
instructions (conditional and unconditional), integer add/sub/mul, signed division,
remainder, loads, stores, and PHIs. Counts are nonnegative integers; absence of an
opcode means zero, absent required fields mean invalid data. Defer unreliable loop
indicators. Freeze ordered names, extraction stage, schema version and validation
in T20. Never derive features from held-out runtime measurements.

Proposed model: RandomForestRegressor predicts median runtime_ns for a program/
candidate pair using static features and documented candidate encoding; choose the
smallest finite positive prediction. Seed 2026. T27 specifies hyperparameters,
training command, dependency versions and model manifest before final testing.
No inference or model currently exists. T22 will freeze schema_version, program ID,
features, candidates and response fields selected_pipeline, predicted_runtime_ns,
model_version with strict version/shape/candidate checks. Missing/invalid/timeout
model calls emit O2 fallback plus reason; invalid compiler configuration aborts.

Split whole program families into training/validation/test, proposed 60/20/20 only
if corpus size supports distinct families. If too small, record a revised grouped
validation design and its limits before testing. Keep all variants, inputs,
candidates and repeated measurements of each family in one partition. Freeze IDs,
hashes and seed; fit preprocessing only on training. Tune on validation only; run
the final test once after model/protocol freeze. T33 audits leakage and records the
actual number of independent families; do not invent sample sizes.

Compare fixed O2, fixed O3, ML policy and random selection over the same candidate
allowlist and held-out inputs. For a policy that compiles one selected candidate,
random gets one uniformly sampled candidate (budget k=1), not three measurements
and an oracle pick. If using k>1, give both methods k candidate evaluations and
identical correctness/timing budgets; count all search/compilation cost. Offline
oracle dataset collection is separately recorded. Repeat random seeds 2026–2055
as policy replicates, not independent programs. Do not tune seeds on test results.

Metrics: speedup = baseline median runtime / selected median runtime (>1 faster);
selection regret = selected median / best valid candidate median - 1 (candidate-set
oracle, not a global optimal pipeline). Report per-program runtimes, medians/IQR,
correctness rate, binary bytes/change, compile, optimizer, selector-process and
model inference costs separately; total end-to-end latency includes them all.
Aggregate program speedups with geometric mean, report both baselines, and use
family-cluster bootstrap uncertainty only if independent group count supports it.
Report raw sample counts, failures and tied/noisy candidates; preserve negative
results. Do not equate noisy minimum timings with a perfect oracle.

Threats: tiny/unrepresentative corpus; family similarity; constant-folded workloads;
process-start overhead; machine noise; CPU-specific choices; drift in LLVM/libraries;
limited three-pipeline headroom; model serialization and IPC costs; multiple tuning
attempts; finite noisy reference. This protocol supports conclusions only within
the measured environment, workload and candidate set. Follow
[the measurement plan](benchmarking.md); all final plots must be script-generated.
