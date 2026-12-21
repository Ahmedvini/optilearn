"""Strict JSON contracts shared by collection, training and inference."""

import hashlib
import json
import math
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

SCHEMA = 1
FEATURE_SCHEMA = 1
CANDIDATES = ["O1", "O2", "O3"]
FEATURES = (
    "functions", "basic_blocks", "instructions", "branches", "int_add", "int_sub",
    "int_mul", "signed_div", "signed_rem", "loads", "stores", "phis",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def is_int(value):
    return type(value) is int


def is_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def is_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def require_keys(value, keys, name):
    require(isinstance(value, dict) and value.keys() == set(keys), f"invalid {name} fields")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest_bytes(contents):
    return hashlib.sha256(contents).hexdigest()


def digest_file(path):
    return digest_bytes(Path(path).read_bytes())


def _object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON object key")
    return result


def _invalid_constant(value):
    raise ValueError(f"nonfinite JSON constant: {value}")


def parse_json(contents):
    return json.loads(contents, object_pairs_hook=_object, parse_constant=_invalid_constant)


def read_json(path):
    return parse_json(Path(path).read_bytes())


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        try:
            staged.write(canonical(value) + b"\n")
            staged.close()
            Path(staged.name).replace(path)
        finally:
            Path(staged.name).unlink(missing_ok=True)


def validate_features(value):
    require_keys(value, FEATURES, "feature")
    require(all(is_int(value[key]) and 0 <= value[key] <= 2**63 - 1 for key in FEATURES),
            "feature counts must be nonnegative 64-bit integers")
    return value


def validate_feature_record(record):
    require_keys(record, ("feature_schema_version", "program_id", "features"), "feature record")
    require(is_int(record["feature_schema_version"])
            and record["feature_schema_version"] == FEATURE_SCHEMA, "incompatible feature schema")
    require(is_digest(record["program_id"]), "invalid program SHA-256")
    validate_features(record["features"])
    return record
