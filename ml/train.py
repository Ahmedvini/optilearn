"""Fit a versioned Ridge model using independent train and validation partitions."""

import argparse
import math
import statistics
import sys
from pathlib import Path

import numpy as np
import sklearn
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from ml.contracts import (
    CANDIDATES, FEATURES, FEATURE_SCHEMA, SCHEMA, canonical, digest_bytes, digest_file,
    is_digest, is_int, is_number, read_json, require, validate_features, write_json,
)
from ml.model import choose_pipeline, predictions, validate_model, vector

ALPHAS = (0.1, 1.0, 10.0, 100.0)


def read_partition(directory, index, partition):
    path = directory / f"{partition}.json"
    require(digest_file(path) == index["partitions"][partition]["sha256"], "partition hash mismatch")
    data = read_json(path)
    group = index["split"][partition]
    require(data["schema_version"] == SCHEMA and data["feature_schema_version"] == FEATURE_SCHEMA
            and data["partition"] == partition and data["families"] == group, "wrong partition")
    rows = data["rows"]
    require(isinstance(rows, list) and len(rows) == index["partitions"][partition]["rows"] and rows,
            "missing partition rows")
    programs = {}
    families = set()
    for row in rows:
        identifier, candidate = row["program_id"], row["candidate"]
        require(isinstance(identifier, str) and row["family"] in group and candidate in CANDIDATES,
                "partition row has an incompatible group or candidate")
        require(is_digest(row["source_hash"]) and is_number(row["runtime_median_ns"])
                and row["runtime_median_ns"] > 0, "invalid regression target or source hash")
        validate_features(row["features"])
        families.add(row["family"])
        by_candidate = programs.setdefault(identifier, {})
        require(candidate not in by_candidate, "duplicate program/candidate pair")
        by_candidate[candidate] = row
    require(sorted(families) == group and sorted(programs) == index["partitions"][partition]["programs"],
            "partition group or program membership mismatch")
    for candidates in programs.values():
        require(set(candidates) == set(CANDIDATES), "missing candidate")
        first = candidates[CANDIDATES[0]]
        require(all(row["features"] == first["features"] and row["source_hash"] == first["source_hash"]
                    and row["family"] == first["family"] for row in candidates.values()),
                "program metadata changed across candidates")
    return rows, programs


def validate_index(index):
    require(index["schema_version"] == SCHEMA and index["feature_schema_version"] == FEATURE_SCHEMA
            and is_int(index["seed"]), "invalid dataset index")
    all_families, all_programs = set(), set()
    for name in ("train", "validation", "holdout"):
        families = index["split"][name]
        members = index["partitions"][name]["programs"]
        require(isinstance(families, list) and families == sorted(set(families)) and families
                and isinstance(members, list) and members == sorted(set(members)) and members
                and not all_families.intersection(families) and not all_programs.intersection(members),
                "dataset split has overlapping families or program IDs")
        all_families.update(families)
        all_programs.update(members)


def tuning_regret(model, validation):
    results = []
    for candidates in validation.values():
        prediction = predictions(model, candidates[CANDIDATES[0]]["features"])
        choice = choose_pipeline(prediction)
        runtimes = {key: value["runtime_median_ns"] for key, value in candidates.items()}
        results.append(runtimes[choice] / min(runtimes.values()) - 1.0)
    return statistics.fmean(results)


def fit(directory, output):
    index = read_json(directory / "index.json")
    validate_index(index)
    training, _ = read_partition(directory, index, "train")
    _, validation = read_partition(directory, index, "validation")
    x = [vector(row["features"], row["candidate"]) for row in training]
    y = [math.log(row["runtime_median_ns"]) for row in training]
    scaler = StandardScaler().fit(x)
    matrix = scaler.transform(x)
    best_score = math.inf
    selected = None
    trials = []
    for alpha in ALPHAS:
        regressor = Ridge(alpha=alpha, solver="svd").fit(matrix, y)
        model = {
            "schema_version": SCHEMA, "feature_schema_version": FEATURE_SCHEMA,
            "candidates": CANDIDATES, "features": list(FEATURES),
            "parameters": {"intercept": float(regressor.intercept_),
                           "coefficients": regressor.coef_.tolist(),
                           "means": scaler.mean_.tolist(), "scales": scaler.scale_.tolist()},
        }
        regret = tuning_regret(model, validation)
        trials.append({"alpha": alpha, "validation_mean_regret": regret})
        if regret < best_score:
            best_score, selected = regret, (alpha, model)
    alpha, model = selected
    model["training"] = {
        "estimator": "Ridge", "solver": "svd", "target": "log(runtime_median_ns)",
        "alpha": alpha, "validation_trials": trials, "seed": index["seed"],
        "split": index["split"], "dataset_index_sha256": digest_file(directory / "index.json"),
        "partition_hashes": {key: value["sha256"] for key, value in index["partitions"].items()},
        "versions": {"python": sys.version.split()[0], "numpy": np.__version__,
                     "scikit-learn": sklearn.__version__},
    }
    model["model_version"] = digest_bytes(canonical(model))
    write_json(output, validate_model(model))
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        model = fit(args.dataset, args.output)
        print(f"Trained model {model['model_version']} at {args.output}")
    except (OSError, TypeError, ValueError, KeyError, OverflowError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
