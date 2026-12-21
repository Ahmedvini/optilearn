# LLVM feature and selector schemas

Feature schema version 1 is extracted from verified LLVM 18.1.3 IR immediately
after lowering and before optimization. Each feature is an integer count. The
canonical model order is:

| Key | Count |
|---|---|
| functions | Defined functions, excluding declarations such as the trap intrinsic |
| basic_blocks | Blocks in defined functions |
| instructions | All instructions in defined functions |
| branches | Conditional and unconditional LLVM `br` instructions |
| int_add | LLVM `add` instructions |
| int_sub | LLVM `sub` instructions, including lowered negation |
| int_mul | LLVM `mul` instructions |
| signed_div | LLVM `sdiv` instructions |
| signed_rem | LLVM `srem` instructions |
| loads | LLVM `load` instructions |
| stores | LLVM `store` instructions |
| phis | LLVM `phi` instructions |

Zero is a valid count. An absent, extra, negative or noninteger feature is a
protocol error. Changing extraction stage, meaning, or feature ordering requires
a schema bump and retraining. JSON object key order has no meaning.

## Native inference

The compiler reads the canonical model written by `ml.train`, capped at 64 KiB.
It checks the model schema, nonnegative integer feature counts, candidate
list, parameter shapes and model digest. It applies the frozen feature transform and Ridge
coefficients to predict a finite positive runtime for each candidate. O1 or O3
is selected when its prediction is the fastest and at least 5% below the
predicted O2 runtime. Ties with O2 keep O2. Eligible ties between O1 and O3 use
candidate order. Validation uses the same policy when tuning Ridge alpha.

Use `--selector ml/selector.py` for the Python implementation. The compiler
also uses that implementation to verify otherwise compatible models whose
formatting differs from the canonical output. With `--report`,
`selector_backend` identifies the implementation and `predicted_runtime_ns`
records the selected prediction when available. `predictions_ns` contains all
three predictions. `predicted_gain_pct` shows the percentage reduction from O2
to the fastest predicted candidate, including when the policy keeps O2.
`decision_reason` is `gain_meets_threshold`, `gain_below_threshold`, or
`o2_fastest`. `fallback_reason` stays null when the model runs successfully.
`selector_ns` includes model handling and prediction. `inference_ns` measures
prediction time.

## Python selector protocol

`optilearn features SOURCE` returns the feature schema version, a `program_id`
equal to the lowercase SHA-256 of the exact source bytes, and a `features` object.
The compiler's selector request adds `schema_version: 1` and
`candidates: ["O1","O2","O3"]`. The selector reads one JSON object from a temporary request file and returns one
JSON object on stdout. A synthetic request for a constant-return program is:

```json
{"schema_version":1,"feature_schema_version":1,"program_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","candidates":["O1","O2","O3"],"features":{"functions":1,"basic_blocks":1,"instructions":1,"branches":0,"int_add":0,"int_sub":0,"int_mul":0,"signed_div":0,"signed_rem":0,"loads":0,"stores":0,"phis":0}}
```

A synthetic response is:

```json
{"schema_version":1,"feature_schema_version":1,"candidates":["O1","O2","O3"],"selected_pipeline":"O2","predicted_runtime_ns":123456,"inference_time_ns":15000,"model_version":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","predictions_ns":{"O1":124050,"O2":123456,"O3":120000}}
```

The prediction is a finite positive runtime in nanoseconds. Inference time is the
selector's integer prediction time, excluding interpreter startup and model
loading. The compiler measures the total subprocess time. The model version is
the lowercase SHA-256 of its canonical JSON payload before adding the version
field. The response must match both schema versions and the exact candidate list.
When `predictions_ns` is present, the driver validates the map and applies the
same policy as native inference. The map must include a positive finite number
for each candidate and agree with `predicted_runtime_ns` for the reported
pipeline. For a legacy response with seven fields, the driver uses the
selector's reported choice and sets `decision_reason` to `custom_selector`.

The compiler bounds Python selector execution to two seconds and response size to
16 KiB, passing paths as separate arguments. Missing or incompatible models,
failed subprocesses, timeouts and malformed responses log a fallback reason and
use O2. Invalid pipeline configuration is a compilation error.

For a synthetic request with `features.phis` omitted, the Python selector
rejects the request. A synthetic reply that changes `selected_pipeline` to `O0`
or sets `predicted_runtime_ns` to `0` is rejected by the driver. With
`--report`, the latter cases produce `"pipeline":"O2"` and
`"fallback_reason":"incompatible selector response"`.
