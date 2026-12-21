"""Validate raw measurements and publish a reproducible family-grouped split."""

import argparse
from pathlib import Path

from benchmarks.measure import CANDIDATES, MANIFEST, manifest, split_families, summarize
from ml.contracts import (
    FEATURE_SCHEMA, SCHEMA, digest_file, is_int, is_number, read_json, require,
    validate_feature_record, write_json,
)

PARTITIONS = ("train", "validation", "holdout")


def validated_rows(data, manifest_path):
    require(isinstance(data, dict) and data.get("schema_version") == SCHEMA
            and data.get("protocol") == "fixed-candidate-collection", "unsupported raw dataset")
    require(isinstance(data.get("rows"), list) and data["rows"], "missing raw rows")
    require(is_int(data.get("seed")), "missing split seed")
    warmups, repetitions = data.get("warmups"), data.get("repetitions")
    require(is_int(warmups) and warmups >= 1 and is_int(repetitions) and repetitions >= 2,
            "invalid repetition protocol")
    programs = manifest(manifest_path, verify_references=False)
    expected = {program["id"]: program for program in programs}
    require(data["environment"]["manifest_sha256"] == digest_file(manifest_path),
            "measurement manifest hash mismatch")
    require(data["environment"]["llvm"] == "18.1.3", "unexpected LLVM version")
    require(data["split"] == split_families(programs, data["seed"]), "split does not match seed")
    seen = set()
    feature_records = {}
    rows = []
    for row in data["rows"]:
        identifier, candidate = row["program"]["id"], row["mode"]
        program = expected.get(identifier)
        require(program is not None and row["program"] == program and candidate in CANDIDATES,
                f"invalid program or candidate: {identifier}/{candidate}")
        key = (identifier, candidate)
        require(key not in seen, f"duplicate candidate row: {key}")
        seen.add(key)
        features = validate_feature_record(row["feature_record"])
        require(features["program_id"] == program["source_hash"], "feature source hash mismatch")
        require(feature_records.setdefault(identifier, features) == features,
                "different features across candidates")
        require(row["failure"] is None and len(row["samples"]) == warmups + repetitions,
                f"failed candidate or missing samples: {key}")
        require(row["report"]["pipeline"] == candidate and row["report"]["fallback_reason"] is None,
                "pipeline does not match measured candidate")
        require(is_int(row["size_bytes"]) and row["size_bytes"] > 0, "invalid binary size")
        for index, sample in enumerate(row["samples"]):
            runtime = sample["runtime_ns"]
            command = sample["command"]
            require(sample["correct"] is True and sample["failure"] is None
                    and sample["index"] == index and sample["warmup"] is (index < warmups)
                    and command["status"] == 0 and command["failure"] is None
                    and is_int(runtime) and 0 < runtime <= command["wall_ns"]
                    and command["stdout"].split() == [str(program["expected"]), str(runtime)],
                    f"invalid or incorrect sample: {key}/{index}")
        summary = summarize(row)
        require(summary is not None and row["summary"] == summary, f"inconsistent summary: {key}")
        require(is_number(summary["runtime_median_ns"]) and summary["runtime_median_ns"] > 0,
                f"invalid median: {key}")
        rows.append({"program_id": identifier, "source_hash": program["source_hash"],
                     "family": program["family"], "candidate": candidate,
                     "features": features["features"], **summary})
    require(seen == {(program, candidate) for program in expected for candidate in CANDIDATES},
            "dataset is missing program/candidate combinations")
    return sorted(rows, key=lambda row: (row["program_id"], row["candidate"]))


def prepare(raw, output, manifest_path=MANIFEST):
    data = read_json(raw)
    rows = validated_rows(data, manifest_path)
    files = {}
    for partition in PARTITIONS:
        path = output / f"{partition}.json"
        group = data["split"][partition]
        selected = [row for row in rows if row["family"] in group]
        write_json(path, {
            "schema_version": SCHEMA, "feature_schema_version": FEATURE_SCHEMA,
            "partition": partition, "families": group, "rows": selected,
        })
        files[partition] = {"sha256": digest_file(path), "rows": len(selected),
                            "programs": sorted({row["program_id"] for row in selected})}
    index = {
        "schema_version": SCHEMA, "feature_schema_version": FEATURE_SCHEMA,
        "raw_sha256": digest_file(raw), "environment": data["environment"],
        "seed": data["seed"], "split": data["split"], "partitions": files,
        "warmups": data["warmups"], "repetitions": data["repetitions"],
    }
    write_json(output / "index.json", index)
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    try:
        index = prepare(args.raw, args.output, args.manifest)
        print({part: index["partitions"][part]["rows"] for part in PARTITIONS})
    except (OSError, TypeError, ValueError, KeyError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
