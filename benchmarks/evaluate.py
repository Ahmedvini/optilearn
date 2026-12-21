"""Measure a frozen policy on its holdout families and compare deployment costs."""

import argparse
import random
import statistics
from pathlib import Path

from benchmarks.measure import (
    CANDIDATES, MANIFEST, environment, manifest, measure, split_families, timestamp,
)
from ml.contracts import SCHEMA, digest_file, read_json, require, write_json
from ml.model import validate_model
from ml.train import read_partition, validate_index

RANDOM_SEEDS = range(2026, 2056)


def metrics(row):
    summary = row["summary"]
    report = row["report"]
    return {
        **summary,
        "pipeline": report["pipeline"], "binary_bytes": row["size_bytes"],
        "compiler_ns": row["compiler"]["wall_ns"], "optimizer_ns": report["optimization_ns"],
        "linker_ns": row["linker"]["wall_ns"], "selector_ns": report["selector_ns"],
        "inference_ns": report["inference_ns"],
        "selector_backend": report.get("selector_backend"),
        "decision_reason": report.get("decision_reason"),
        "predictions_ns": report.get("predictions_ns"),
        "predicted_gain_pct": report.get("predicted_gain_pct"),
        "compile_and_link_ns": row["compiler"]["wall_ns"] + row["linker"]["wall_ns"],
        "runtime_process_median_ns": statistics.median(
            sample["command"]["wall_ns"] for sample in row["samples"] if not sample["warmup"]
        ),
        "model_version": report["model_version"], "fallback_reason": report["fallback_reason"],
    }


def compare(rows):
    grouped = {}
    families = {}
    for row in rows:
        identifier = row["program"]["id"]
        require(row["summary"] is not None, f"incorrect or failed {identifier}/{row['mode']}")
        grouped.setdefault(identifier, {})[row["mode"]] = metrics(row)
        families[identifier] = row["program"]["family"]
    comparisons = {}
    for identifier, modes in sorted(grouped.items()):
        require(set(modes) == {*CANDIDATES, "ML"}, "missing policy measurement")
        runtimes = {mode: value["runtime_median_ns"] for mode, value in modes.items()}
        chosen = modes["ML"]["pipeline"]
        oracle = min(CANDIDATES, key=runtimes.__getitem__)
        random_rows = []
        for seed in RANDOM_SEEDS:
            # A policy receives this workload's one candidate compilation and its measurements.
            choice = random.Random(f"{seed}:{identifier}").choice(CANDIDATES)
            random_rows.append({
                "seed": seed, "candidate": choice, **modes[choice],
                "speedup_over_O2": runtimes["O2"] / runtimes[choice],
                "speedup_over_O3": runtimes["O3"] / runtimes[choice],
                "regret": runtimes[choice] / runtimes[oracle] - 1,
            })
        comparisons[identifier] = {
            "family": families[identifier], "modes": modes, "oracle_candidate": oracle, "ml_candidate_regret": (
                runtimes[chosen] / runtimes[oracle] - 1
            ),
            "ml_speedup_over_O2": runtimes["O2"] / runtimes["ML"],
            "ml_speedup_over_O3": runtimes["O3"] / runtimes["ML"],
            "ml_compile_delta_ns": modes["ML"]["compile_and_link_ns"] - modes["O2"]["compile_and_link_ns"],
            "ml_binary_delta_bytes": modes["ML"]["binary_bytes"] - modes["O2"]["binary_bytes"],
            "random_budget": 1, "random": random_rows,
        }
    return comparisons


def write_report(path, result):
    def milliseconds(ns):
        return f"{ns / 1e6:.3f}"

    comparisons = result["comparisons"]
    environment = result["environment"]
    selection = result["selection"]
    lines = [
        "# Held-out evaluation",
        "",
        f"Compiler revision `{environment['revision']}`, LLVM {environment['llvm']}, "
        f"{environment['cpu']}, CPU affinity {environment['affinity']}. "
        f"Runtime is the median of {result['repetitions']} timed workload calls in separate "
        f"processes after {result['warmups']} warm-up per program and mode.",
        "",
        f"The split contained {len(selection['split']['train'])} training, "
        f"{len(selection['split']['validation'])} validation, and "
        f"{len(selection['split']['holdout'])} held-out families. "
        f"The frozen Ridge model used alpha {selection['alpha']} and seed {selection['seed']}. "
        f"Model SHA-256 is `{result['model_version']}`.",
        "",
        f"All {len(comparisons) * 4} program/mode pairs passed correctness and every measured "
        "ML invocation selected a candidate through the model.",
        "",
        "| Program | ML choice | Fixed O2 ms | Fixed O3 ms | ML ms | ML IQR ms | O2/ML | O3/ML | Candidate regret |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, data in comparisons.items():
        modes = data["modes"]
        times = " | ".join(milliseconds(modes[mode]["runtime_median_ns"]) for mode in ("O2", "O3", "ML"))
        lines.append(
            f"| {name} | {modes['ML']['pipeline']} | {times} | "
            f"{milliseconds(modes['ML']['runtime_iqr_ns'])} | {data['ml_speedup_over_O2']:.3f}× | "
            f"{data['ml_speedup_over_O3']:.3f}× | {data['ml_candidate_regret']:.2%} |"
        )
    def family_weighted_speedup(key):
        ratios = {}
        for comparison in comparisons.values():
            ratios.setdefault(comparison["family"], []).append(comparison[key])
        return statistics.geometric_mean(statistics.geometric_mean(values) for values in ratios.values())

    o2 = family_weighted_speedup("ml_speedup_over_O2")
    o3 = family_weighted_speedup("ml_speedup_over_O3")
    lines += [
        "",
        f"Family-weighted geometric mean runtime speedup was **{o2:.3f}× against O2** and "
        f"**{o3:.3f}× against O3**. Ratios below 1 indicate a slowdown. The true "
        "candidate effect may be smaller than run-to-run variation.",
        "",
        "| Program | Fixed O2 compile + link ms | Fixed O3 compile + link ms | ML compile + link ms | ML selector ms | ML inference ms | O2/O3/ML bytes |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, data in comparisons.items():
        modes = data["modes"]
        totals = " | ".join(milliseconds(modes[mode]["compile_and_link_ns"]) for mode in ("O2", "O3", "ML"))
        ml = modes["ML"]
        sizes = " / ".join(str(modes[mode]["binary_bytes"]) for mode in ("O2", "O3", "ML"))
        lines.append("| " + " | ".join((name, totals, milliseconds(ml["selector_ns"]),
                                         milliseconds(ml["inference_ns"]), sizes)) + " |")
    lines += [
        "",
        "The random policy sampled one pipeline per program and seed, matching the selector's "
        "one-candidate deployment budget. It uses the isolated measurements for that sampled "
        "candidate, including compilation and linking, and never picks the best of multiple runs.",
        "",
        "| Program | Median O2/random speedup | Range O2/random | Median regret |",
        "|---|---:|---:|---:|",
    ]
    for name, data in comparisons.items():
        outcomes = [item["speedup_over_O2"] for item in data["random"]]
        regret = statistics.median(item["regret"] for item in data["random"])
        lines.append(f"| {name} | {statistics.median(outcomes):.3f}× | "
                     f"{min(outcomes):.3f}–{max(outcomes):.3f}× | {regret:.2%} |")
    lines += [
        "",
        "Regret uses the contemporaneous fixed-pipeline candidate medians. The separate ML "
        "execution timings reflect additional run-to-run noise even when its pipeline matches "
        "a baseline. Repeated inputs within a family share the same program, so workloads and "
        "random seeds do not increase the independent family count. These descriptive results support "
        "reproducing the selection and measuring its costs on this corpus and host.",
        "",
        f"Raw collection SHA-256 `{selection['raw_sha256']}`. "
        f"Evaluation artifact SHA-256 `{digest_file(result['artifact'])}`. See the "
        "[reproduction commands](experiment-protocol.md).",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def evaluate(args):
    programs = manifest(args.manifest, verify_references=False)
    index_path = args.dataset / "index.json"
    index = read_json(index_path)
    validate_index(index)
    model = validate_model(read_json(args.model))
    training = model["training"]
    require(training["dataset_index_sha256"] == digest_file(index_path)
            and training["split"] == index["split"] and training["seed"] == index["seed"],
            "model and dataset split disagree")
    require(index["split"] == split_families(programs, index["seed"]), "unexpected holdout split")
    _, holdout = read_partition(args.dataset, index, "holdout")
    workloads = [program for program in programs if program["family"] in index["split"]["holdout"]]
    require(sorted(holdout) == sorted(program["id"] for program in workloads),
            "holdout workloads do not match frozen program IDs")

    current = environment(args.driver, args.manifest)
    for key in ("llvm", "compiler_sha256", "manifest_sha256", "config_sha256", "wrapper_sha256",
                "affinity"):
        require(current[key] == index["environment"][key], f"measurement context changed: {key}")
    started = timestamp()
    rows = measure(args.driver, workloads, (*CANDIDATES, "ML"), index["repetitions"],
                   index["warmups"], index["seed"], args.model)
    failures = [row for row in rows if row["summary"] is None or (
        row["mode"] == "ML" and (row["report"]["fallback_reason"] is not None
                                 or row["report"]["model_version"] != model["model_version"])
    )]
    result = {
        "schema_version": SCHEMA, "protocol": "frozen-holdout-evaluation", "started": started,
        "finished": timestamp(), "environment": current, "repetitions": index["repetitions"],
        "warmups": index["warmups"], "model_version": model["model_version"],
        "selection": {"seed": index["seed"], "split": index["split"], "alpha": training["alpha"],
                      "raw_sha256": index["raw_sha256"]},
        "rows": rows, "comparisons": {} if failures else compare(rows),
    }
    write_json(args.output, result)
    require(not failures, "holdout evaluation contains failures or selector fallback; see raw output")
    if args.report:
        write_report(args.report, dict(result, artifact=args.output))
    families = len(index["split"]["holdout"])
    print(f"Measured {len(workloads)} workloads across {families} held-out families, "
          f"{len(rows)} policy rows at {args.output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        evaluate(args)
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
