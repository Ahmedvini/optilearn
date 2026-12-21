# Validation ablations

These experiments use the frozen Ridge model from the
[initial evaluation](held-out-results.md) and its two validation families,
`digit_sum` and `divisor_count`. The model digest and validation partition
hash are included in each generated result. The validation families were also
used to select the Ridge penalty, which limits these results to exploratory
diagnostics.

## Pipeline eligibility

Does offering O1 change the frozen policy's choice relative to offering only
O2 and O3? Compare the same predictions under both eligible sets. Both the
model and seeded random policy can select one candidate. Runtimes come from
the original correctness-checked candidate measurements, and all regrets use
the best measured runtime among O1, O2 and O3 as the reference. The random
means use the original 30 seeds, 2026–2055.

| Program | Choice with O1 | Choice without O1 | Model regret in both cases | Random mean regret with O1 | Random mean regret without O1 |
|---|---|---|---:|---:|---:|
| `digit_sum` | O2 | O2 | 3.77% | 2.91% | 2.39% |
| `divisor_count` | O2 | O2 | 0.00% | 0.06% | 0.05% |

Removing O1 leaves the measured model choices and runtimes unchanged. O3 had
the lowest observed median for `digit_sum`, and O2 had the lowest observed
median for `divisor_count`. Restricting the eligible set changes the random
policy's draws. The random seeds use the same two workloads, so they do not
increase the number of independent validation observations.

```bash
.venv/bin/python -m ml.ablation pipelines \
  --dataset data/release/split --model ml/models/model.json \
  --output data/release/pipeline-ablation.json
```

## Sensitivity to IR features

How much does replacing a single feature change the model's relative runtime
predictions? Replace each validation count with that feature's lower median
across training programs. Score all three candidates with the frozen model.
For each feature, take the mean absolute shift in pairwise log runtime ratios
across both validation programs and all three candidate pairs. The policy
retains a one-candidate deployment budget.

| Feature | Replacement count | Mean absolute log-ratio shift |
|---|---:|---:|
| Integer multiplication | 0 | 0.02193 |
| Signed division | 0 | 0.00610 |
| Branches | 4 | 0.00345 |
| Integer addition | 2 | 0.00215 |

These were the four largest shifts. Checking all 12 features yielded zero
selection changes. Multiplication moved the relative predictions most on
these two programs. IR counts can be correlated, and replacing one count can
produce a combination absent from real IR. These results describe the frozen
model's sensitivity on this split.

```bash
.venv/bin/python -m ml.ablation features \
  --dataset data/release/split --model ml/models/model.json \
  --output data/release/feature-sensitivity.json
```
