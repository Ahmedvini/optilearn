"""Run bounded, dependency-free inference on a validated model and request."""

import sys
from pathlib import Path
from time import perf_counter_ns

# The compiler invokes this file directly, including when its cwd is elsewhere.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.contracts import (
    CANDIDATES, FEATURE_SCHEMA, SCHEMA, canonical, is_digest, is_int, parse_json, require,
    require_keys, validate_features,
)
from ml.model import choose_pipeline, predictions, validate_model

REQUEST_LIMIT = 16 * 1024
MODEL_LIMIT = 64 * 1024


def read_limited(path, limit):
    with Path(path).open("rb") as source:
        contents = source.read(limit + 1)
    require(len(contents) <= limit, "JSON input exceeds size limit")
    return parse_json(contents)


def select(request, model):
    require_keys(request, ("schema_version", "feature_schema_version", "program_id",
                           "candidates", "features"), "selector request")
    require(is_int(request["schema_version"]) and request["schema_version"] == SCHEMA
            and is_int(request["feature_schema_version"])
            and request["feature_schema_version"] == FEATURE_SCHEMA
            and is_digest(request["program_id"]) and request["candidates"] == CANDIDATES,
            "incompatible selector request")
    validate_features(request["features"])
    start = perf_counter_ns()
    values = predictions(model, request["features"])
    candidate = choose_pipeline(values)
    return {
        "schema_version": SCHEMA, "feature_schema_version": FEATURE_SCHEMA,
        "candidates": CANDIDATES, "selected_pipeline": candidate,
        "predicted_runtime_ns": values[candidate], "inference_time_ns": perf_counter_ns() - start,
        "model_version": model["model_version"], "predictions_ns": values,
    }


def main():
    if len(sys.argv) != 3:
        return 2
    try:
        model = validate_model(read_limited(sys.argv[1], MODEL_LIMIT))
    except (OSError, TypeError, ValueError, OverflowError):
        return 3
    try:
        request = read_limited(sys.argv[2], REQUEST_LIMIT)
        print(canonical(select(request, model)).decode())
    except (OSError, TypeError, ValueError, OverflowError):
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
