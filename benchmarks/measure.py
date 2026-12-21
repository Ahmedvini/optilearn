"""Collect correctness-gated OptiLang measurements, with no shell invocation."""

import argparse
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.reference import REFERENCES
from ml.contracts import (
    CANDIDATES, SCHEMA, digest_file, is_int, parse_json, read_json, require, require_keys,
    validate_feature_record, write_json,
)

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmarks/manifest.json"
CONFIG = ROOT / "config/pipelines.json"
WRAPPER = ROOT / "benchmarks/run_workload.c"
MODES = (*CANDIDATES, "ML")
COMPILER_TIMEOUT = 20
RUN_TIMEOUT = 10
LINK_FLAGS = ["-O0", "-Wl,--wrap=main"]
REPORT_PREFIX = "optilearn-report "


def time_ns():
    return time.perf_counter_ns()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def run_command(args, timeout):
    args = [str(arg) for arg in args]
    start = time_ns()
    try:
        result = subprocess.run(args, capture_output=True, timeout=timeout, check=False)
        return {
            "argv": args, "wall_ns": time_ns() - start, "status": result.returncode,
            "stdout": result.stdout.decode(errors="replace"),
            "stderr": result.stderr.decode(errors="replace"), "failure": None,
        }
    except subprocess.TimeoutExpired as error:
        return {
            "argv": args, "wall_ns": time_ns() - start, "status": None,
            "stdout": (error.stdout or b"").decode(errors="replace"),
            "stderr": (error.stderr or b"").decode(errors="replace"),
            "failure": "timeout",
        }
    except OSError as error:
        return {
            "argv": args, "wall_ns": time_ns() - start, "status": None,
            "stdout": "", "stderr": str(error), "failure": "launch failed",
        }


def successful(command):
    return command["status"] == 0 and command["failure"] is None


def version(args):
    result = run_command(args, COMPILER_TIMEOUT)
    require(successful(result), f"unable to read tool metadata for {args}: {result['stderr']}")
    return result["stdout"].strip()


def manifest(path, verify_references=True):
    value = read_json(path)
    require_keys(value, ("schema_version", "programs"), "manifest")
    require(is_int(value["schema_version"]) and value["schema_version"] == SCHEMA,
            "incompatible manifest schema")
    require(isinstance(value["programs"], list) and value["programs"], "manifest has no programs")
    entries = []
    ids = set()
    source_families = {}
    workloads = set()
    for entry in value["programs"]:
        require_keys(entry, ("id", "family", "input", "expected", "source"), "program")
        for name in ("id", "family"):
            require(isinstance(entry[name], str) and re.fullmatch(r"[a-z0-9_]+", entry[name]),
                    f"invalid program {name}")
        identifier = entry["id"]
        require(identifier not in ids, f"duplicate program ID: {identifier}")
        ids.add(identifier)
        require(is_int(entry["input"]) and 0 < entry["input"] <= 2**31 - 1
                and is_int(entry["expected"]) and -(2**31) <= entry["expected"] <= 2**31 - 1,
                f"invalid workload or result for {identifier}")
        source = entry["source"]
        require(isinstance(source, str)
                and re.fullmatch(r"benchmarks/sources/[a-z0-9_]+\.opt", source),
                f"invalid source path for {identifier}")
        path = ROOT / source
        require(path.resolve().parent == ROOT / "benchmarks/sources",
                f"source escapes benchmark directory: {source}")
        source_hash = digest_file(path)
        family = entry["family"]
        require(source_families.setdefault(source_hash, family) == family,
                f"identical source shared across families: {source}")
        workload = (source_hash, entry["input"])
        require(workload not in workloads, f"duplicate source/input workload: {identifier}")
        workloads.add(workload)
        if verify_references:
            reference = REFERENCES.get(identifier) or REFERENCES.get(path.stem)
            require(reference is not None, f"missing independent reference for {identifier}")
            require(reference(entry["input"]) == entry["expected"],
                    f"independent reference disagrees for {identifier}")
        entries.append(dict(entry, source_hash=source_hash))
    return entries


def split_families(programs, seed):
    families = sorted({program["family"] for program in programs})
    require(len(families) >= 5, "need at least five independent program families")
    random.Random(seed).shuffle(families)
    held = max(1, len(families) // 5)
    return {
        "train": sorted(families[held * 2:]),
        "validation": sorted(families[held:held * 2]),
        "holdout": sorted(families[:held]),
    }


def proc_value(path, prefix):
    try:
        return next((line.split(":", 1)[1].strip() for line in Path(path).read_text().splitlines()
                     if line.startswith(prefix) and ":" in line), None)
    except OSError:
        return None


def environment(driver, manifest_path):
    cpu_governor = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    return {
        "platform": platform.platform(), "machine": platform.machine(),
        "python": sys.version, "cpu": proc_value("/proc/cpuinfo", "model name"),
        "memory": proc_value("/proc/meminfo", "MemTotal"),
        "affinity": sorted(os.sched_getaffinity(0)),
        "cpu0_governor": cpu_governor.read_text().strip() if cpu_governor.is_file() else None,
        "compiler": version([driver, "--version"]), "clang": version(["clang-18", "--version"]),
        "llvm": version(["llvm-config-18", "--version"]),
        "revision": version(["git", "-C", ROOT, "rev-parse", "HEAD"]),
        "dirty": bool(version(["git", "-C", ROOT, "status", "--porcelain"])),
        "compiler_sha256": digest_file(driver), "manifest_sha256": digest_file(manifest_path),
        "config_sha256": digest_file(CONFIG), "wrapper_sha256": digest_file(WRAPPER),
        "wrapper_link_flags": LINK_FLAGS,
    }


def compile_mode(driver, source, directory, mode, model):
    ir = directory / f"{mode}.ll"
    executable = directory / mode
    flags = ["--ml-guided", "--model", model] if mode == "ML" else ["--pipeline", mode]
    compiler = run_command([driver, "compile", source, "--config", CONFIG, *flags,
                            "--report", "--emit-ir", ir], COMPILER_TIMEOUT)
    row = {"mode": mode, "compiler": compiler, "linker": None, "report": None,
           "size_bytes": None, "failure": "compiler failed", "samples": []}
    if not successful(compiler):
        return row
    reports = [line[len(REPORT_PREFIX):] for line in compiler["stderr"].splitlines()
               if line.startswith(REPORT_PREFIX)]
    try:
        require(len(reports) == 1, "expected exactly one compiler report")
        report = parse_json(reports[0])
        require(isinstance(report, dict) and report.get("pipeline") in CANDIDATES,
                "invalid compiler report")
        row["report"] = report
    except (TypeError, ValueError) as error:
        row["failure"] = str(error)
        return row
    linker = run_command(["clang-18", *LINK_FLAGS, "-x", "ir", ir, "-x", "c", WRAPPER,
                          "-o", executable], COMPILER_TIMEOUT)
    row["linker"] = linker
    if not successful(linker):
        row["failure"] = "linker failed"
        return row
    row["size_bytes"] = executable.stat().st_size
    row["failure"] = None
    return row


def sample(executable, program, index, warmup):
    command = run_command([executable, program["input"]], RUN_TIMEOUT)
    result = {"index": index, "warmup": warmup, "command": command, "runtime_ns": None,
              "correct": False, "failure": "execution failed"}
    if successful(command):
        try:
            fields = command["stdout"].split()
            require(len(fields) == 2, "expected result and nanoseconds")
            value, duration = map(int, fields)
            require(value == program["expected"], f"expected {program['expected']}, got {value}")
            require(0 < duration <= command["wall_ns"], "invalid workload duration")
        except ValueError as error:
            result["failure"] = str(error)
        else:
            result.update(runtime_ns=duration, correct=True, failure=None)
    return result


def summarize(row):
    if row["failure"] is not None or not row["samples"] or not all(
        sample["correct"] for sample in row["samples"]
    ):
        return None
    samples = [sample["runtime_ns"] for sample in row["samples"] if not sample["warmup"]]
    q1, _, q3 = statistics.quantiles(samples, n=4, method="inclusive") if len(samples) > 1 else (
        samples[0], samples[0], samples[0],
    )
    return {"runtime_median_ns": statistics.median(samples), "runtime_iqr_ns": q3 - q1,
            "runtime_min_ns": min(samples), "runtime_max_ns": max(samples), "repetitions": len(samples)}


def measure(driver, programs, modes, iterations, warmups, seed, model=None):
    randomizer = random.Random(seed)
    results = []
    for program in programs:
        source = ROOT / program["source"]
        command = run_command([driver, "features", source], COMPILER_TIMEOUT)
        require(successful(command), f"feature extraction failed for {program['id']}: {command['stderr']}")
        features = validate_feature_record(parse_json(command["stdout"]))
        require(features["program_id"] == program["source_hash"], "feature source hash mismatch")
        with TemporaryDirectory(prefix="optilearn-bench-") as name:
            directory = Path(name)
            compile_order = randomizer.sample(list(modes), len(modes))
            rows = {mode: compile_mode(driver, source, directory, mode, model)
                    for mode in compile_order}
            for index in range(warmups + iterations):
                for mode in randomizer.sample(compile_order, len(compile_order)):
                    row = rows[mode]
                    if row["failure"] is not None:
                        continue
                    record = sample(directory / mode, program, index, index < warmups)
                    row["samples"].append(record)
                    if not record["correct"]:
                        row["failure"] = record["failure"]
            for mode, row in rows.items():
                row["summary"] = summarize(row)
                results.append(dict(row, program=program, feature_record=features))
    return results


def collect(args):
    programs = manifest(args.manifest)
    split = split_families(programs, args.seed)
    metadata = environment(args.driver, args.manifest)
    started = timestamp()
    rows = measure(args.driver, programs, CANDIDATES, args.repetitions, args.warmups, args.seed)
    write_json(args.output, {
        "schema_version": SCHEMA, "protocol": "fixed-candidate-collection",
        "started": started, "finished": timestamp(), "environment": metadata,
        "split": split, "seed": args.seed, "warmups": args.warmups,
        "repetitions": args.repetitions, "rows": rows,
    })
    failures = [f"{row['program']['id']}/{row['mode']}: {row['failure']}"
                for row in rows if row["summary"] is None]
    print(f"Recorded {len(rows)} candidate rows across {len(programs)} programs at {args.output}")
    require(not failures, "failed candidate rows: " + "; ".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--repetitions", type=int, default=15)
    parser.add_argument("--warmups", type=int, default=1)
    args = parser.parse_args()
    try:
        require(args.repetitions >= 2 and args.warmups >= 1, "need two samples and one warm-up")
        collect(args)
    except (OSError, TypeError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
