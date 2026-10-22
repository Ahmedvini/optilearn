# Related-work starting note (T35)

This is an initial source review, not a completed literature review or novelty claim.

- [LLVM MLGO](https://llvm.org/docs/MLGO.html): LLVM documents ML integration into
  compiler optimization decisions such as inlining and register allocation. OptiLearn
  proposes selecting a whole allowlisted pipeline; compare decision granularity,
  training target, overhead and deployment requirements rather than claiming to be
  the first ML compiler.
- [Ashouri et al., A Survey on Compiler Autotuning using Machine Learning (2018)](https://arxiv.org/abs/1801.04405v5):
  organizes work on optimization selection and phase ordering. Use its taxonomy to
  distinguish three-level candidate selection from arbitrary pass ordering.
- [Zhu et al., Compiler Auto-tuning through Multiple Phase Learning (2023)](https://arxiv.org/abs/2304.14908):
  CompTuner uses measured configurations and learned predictions to reduce search
  cost. Its setting motivates explicitly accounting for tuning/evaluation budget.
- [Fursin et al., MILEPOST GCC](https://www.pure.ed.ac.uk/ws/files/7879040/ijpp.pdf):
  a primary paper to read fully during T35, with static program features and
  machine-learning-based tuning as an established line of work.

T35 must expand this into a comparison table (language/workload, candidate space,
features, prediction target, split, baseline, budget, overhead, limits), verify the
papers' full methods, and state the supported contribution. Plausible scope is an
educational frontend plus a reproducible constrained-pipeline evaluation. Whether
any useful improvement or distinct research contribution exists remains unknown.
