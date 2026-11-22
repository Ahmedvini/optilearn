# Pipeline selection

The training workflow fits a scikit-learn Ridge regressor to log median workload
duration. It validates the dataset split and fits preprocessing using training
families before choosing a penalty on validation families. The output is a
versioned JSON model that the Python standard-library selector can score without
loading scikit-learn.

Follow the [reproduction commands](../docs/experiment-protocol.md) to collect data
and train. Use `optilearn compile SOURCE --ml-guided --model MODEL --report` to see
the selected pipeline, model version and timing. See the [feature and selector
contracts](../docs/selector-protocol.md) for compatibility and fallback behavior.

The [validation ablations](../docs/ablation.md) show what changes when O1 is
excluded or one IR feature at a time is replaced with a training-set median.
