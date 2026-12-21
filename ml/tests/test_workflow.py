"""Check measurement and model gates without relying on hardware timings."""

import copy
import sys

import pytest

from benchmarks.measure import manifest, run_command, sample, split_families, summarize, MANIFEST
from ml.ablation import feature_sensitivity
from ml.contracts import (
    CANDIDATES, FEATURES, canonical, digest_bytes, parse_json, read_json, validate_features, write_json,
)
from ml.model import DIMENSIONS, validate_model
from ml.train import validate_index


def test_feature_and_json_validation():
    counts = dict.fromkeys(FEATURES, 0)
    assert validate_features(counts) == counts
    for value in ({}, counts | {"phis": -1}, counts | {"phis": False}, counts | {"extra": 0}):
        with pytest.raises(ValueError):
            validate_features(value)
    for malformed in ('{"x":1,"x":2}', '{"prediction":NaN}'):
        with pytest.raises(ValueError):
            parse_json(malformed)


def test_manifest_and_family_split():
    programs = manifest(MANIFEST, verify_references=False)
    split = split_families(programs, 2026)
    assert split == split_families(list(reversed(programs)), 2026)
    assert sum(map(len, split.values())) == len(set().union(*map(set, split.values())))
    index = {
        "schema_version": 1, "feature_schema_version": 1, "seed": 2026, "split": split,
        "partitions": {key: {"programs": value} for key, value in split.items()},
    }
    validate_index(index)
    leaked = copy.deepcopy(index)
    leaked["split"]["holdout"] = leaked["split"]["train"]
    with pytest.raises(ValueError, match="overlapping"):
        validate_index(leaked)


def test_command_failure_timeout_and_correctness_gate():
    missing = run_command(["/nonexistent/optilearn"], 1)
    assert missing["failure"] == "launch failed"
    stopped = run_command([sys.executable, "-c", "import time; time.sleep(30)"], 0.01)
    assert stopped["failure"] == "timeout"
    result = sample("/nonexistent/optilearn", {"input": 1, "expected": 1}, 0, False)
    assert not result["correct"]
    raw = {"failure": None, "samples": [
        {"runtime_ns": 1000, "warmup": True, "correct": True},
        {"runtime_ns": 10, "warmup": False, "correct": True},
        {"runtime_ns": 30, "warmup": False, "correct": True},
    ]}
    assert summarize(raw)["runtime_median_ns"] == 20
    assert summarize(raw)["runtime_iqr_ns"] == 10
    raw["samples"][0]["correct"] = False
    assert summarize(raw) is None


def test_malformed_model_rejected_even_with_consistent_digest():
    model = {"schema_version": 1, "feature_schema_version": 1, "candidates": ["O1", "O2", "O3"],
             "features": list(FEATURES), "parameters": {}, "training": {}}
    model["model_version"] = digest_bytes(canonical(model))
    with pytest.raises(ValueError, match="parameter"):
        validate_model(model)


def test_median_replacement_reports_a_changed_choice():
    unmasked = dict.fromkeys(FEATURES, 0)
    training = {"train": {candidate: {"features": unmasked} for candidate in CANDIDATES}}
    validation = {
        "validate": {
            candidate: {"features": {**unmasked, "int_mul": 1}} for candidate in CANDIDATES
        }
    }
    coefficients = [0.0] * DIMENSIONS
    o2_features = len(FEATURES) + (1 + len(FEATURES)) + 1
    coefficients[o2_features + FEATURES.index("int_mul")] = -1.0
    model = {"parameters": {
        "intercept": 1.0, "coefficients": coefficients,
        "means": [0.0] * DIMENSIONS, "scales": [1.0] * DIMENSIONS,
    }}

    result = feature_sensitivity(model, training, validation)
    assert result["baseline_choices"] == {"validate": "O2"}
    first, *remaining = result["features"]
    assert first["feature"] == "int_mul"
    assert first["mean_absolute_log_ratio_shift"] > 0
    assert first["selected"] == {"validate": "O1"}
    assert first["changed_choices"] == 1
    assert all(row["changed_choices"] == 0 for row in remaining)



def test_multiple_input_sizes_stay_with_their_source_family(tmp_path):
    expanded = MANIFEST.with_name("manifest.expanded.json")
    programs = manifest(expanded, verify_references=False)
    assert len(programs) == 40
    assert len({program["source_hash"] for program in programs}) == 20
    new_families = {program["family"] for program in programs} - {
        program["family"] for program in manifest(MANIFEST, verify_references=False)
    }
    split = split_families(programs, 2027)
    assert split["holdout"] == ["circle_points", "integer_root", "prime_count", "triangle_count"]
    assert set(split["holdout"]) <= new_families

    original = read_json(expanded)
    first, second = original["programs"][:2]
    path = tmp_path / "manifest.json"
    for replacement, message in (
        ({"family": "different"}, "identical source shared across families"),
        ({"input": first["input"]}, "duplicate source/input workload"),
    ):
        write_json(path, {"schema_version": 1, "programs": [first, second | replacement]})
        with pytest.raises(ValueError, match=message):
            manifest(path, verify_references=False)
