"""Protect the allowlist draft against invalid IDs, fallback, and LLVM drift."""
import json
from pathlib import Path


def test_initial_candidate_allowlist():
    config = json.loads((Path(__file__).resolve().parents[2] / "config/pipelines.json").read_text())
    assert config["schema_version"] == 1
    assert config["llvm_version"] == "18.1.3"
    candidates = config["candidates"]
    assert [candidate["id"] for candidate in candidates] == ["O1", "O2", "O3"]
    assert len({candidate["id"] for candidate in candidates}) == len(candidates)
    assert config["fallback"] == "O2"
    assert config["fallback"] in {candidate["id"] for candidate in candidates}
    for candidate in candidates:
        assert candidate["llvm_pipeline"] == f'default<{candidate["id"]}>'
