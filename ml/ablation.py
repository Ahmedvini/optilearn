"""Analyze the frozen selector using its original validation measurements."""

import argparse
import math
import random
import statistics
from itertools import combinations
from pathlib import Path

from benchmarks.evaluate import RANDOM_SEEDS
from ml.contracts import CANDIDATES, FEATURES, SCHEMA, digest_file, read_json, require, write_json
from ml.model import predictions, validate_model
from ml.train import read_partition, validate_index


def load_validation(dataset, model_path):
    index_path = dataset / "index.json"
    index = read_json(index_path)
    validate_index(index)
    model = validate_model(read_json(model_path))
    training = model["training"]
    require(
        training["dataset_index_sha256"] == digest_file(index_path)
        and training["split"] == index["split"]
        and training["seed"] == index["seed"]
        and training["partition_hashes"]
        == {name: partition["sha256"] for name, partition in index["partitions"].items()},
        "model and dataset split disagree",
    )
    _, validation = read_partition(dataset, index, "validation")
    return index, model, validation


def pipeline_ablation(model, validation):
    """Measure the impact of withholding O1 under a one-candidate budget."""
    pools = {"all": CANDIDATES, "without_O1": [item for item in CANDIDATES if item != "O1"]}
    comparison = {}
    for program, candidates in sorted(validation.items()):
        runtimes = {candidate: row["runtime_median_ns"] for candidate, row in candidates.items()}
        oracle = min(runtimes.values())
        scores = predictions(model, candidates[CANDIDATES[0]]["features"])
        comparison[program] = {"runtimes_ns": runtimes, "policies": {}}
        for name, pool in pools.items():
            chosen = min(pool, key=scores.__getitem__)
            draws = {
                str(seed): random.Random(f"{seed}:{program}").choice(pool)
                for seed in RANDOM_SEEDS
            }
            comparison[program]["policies"][name] = {
                "selected": chosen,
                "speedup_over_O2": runtimes["O2"] / runtimes[chosen],
                "regret": runtimes[chosen] / oracle - 1.0,
                "random_draws": draws,
                "random_mean_regret": statistics.fmean(
                    runtimes[candidate] / oracle - 1.0 for candidate in draws.values()
                ),
            }
    return {"budget": 1, "candidate_pools": pools, "programs": comparison}


def log_ratios(scores):
    log_scores = {candidate: math.log(score) for candidate, score in scores.items()}
    return [log_scores[left] - log_scores[right] for left, right in combinations(CANDIDATES, 2)]


def feature_sensitivity(model, training, validation):
    """Replace one feature at a time with its typical training count."""
    representative = CANDIDATES[0]
    validation_features = {
        program: candidates[representative]["features"]
        for program, candidates in sorted(validation.items())
    }
    baseline = {program: predictions(model, features)
                for program, features in validation_features.items()}
    baseline_choices = {program: min(CANDIDATES, key=scores.__getitem__)
                        for program, scores in baseline.items()}
    baseline_ratios = {program: log_ratios(scores) for program, scores in baseline.items()}
    results = []
    for feature in FEATURES:
        median_count = statistics.median_low(
            candidates[representative]["features"][feature] for candidates in training.values()
        )
        changes = []
        choices = {}
        for program, features in validation_features.items():
            masked = predictions(model, {**features, feature: median_count})
            changes.extend(abs(replacement - original) for replacement, original in
                           zip(log_ratios(masked), baseline_ratios[program], strict=True))
            choices[program] = min(CANDIDATES, key=masked.__getitem__)
        results.append({
            "feature": feature, "replacement_training_count": median_count,
            "mean_absolute_log_ratio_shift": statistics.fmean(changes), "selected": choices,
            "changed_choices": sum(choices[program] != original
                                   for program, original in baseline_choices.items()),
        })
    results.sort(key=lambda row: (-row["mean_absolute_log_ratio_shift"], row["feature"]))
    return {"budget": 1, "baseline_choices": baseline_choices, "features": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=("pipelines", "features"))
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        index, model, validation = load_validation(args.dataset, args.model)
        if args.study == "pipelines":
            report = pipeline_ablation(model, validation)
        else:
            _, training = read_partition(args.dataset, index, "train")
            report = feature_sensitivity(model, training, validation)
            report["train_sha256"] = index["partitions"]["train"]["sha256"]
        write_json(args.output, {
            "schema_version": SCHEMA, "study": args.study, "partition": "validation",
            "families": index["split"]["validation"], "model_version": model["model_version"],
            "validation_sha256": index["partitions"]["validation"]["sha256"], **report,
        })
        print(f"Wrote {args.study} validation analysis to {args.output}")
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
