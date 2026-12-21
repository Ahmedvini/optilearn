"""Exercise an install relocated away from both the build and source trees."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

cmake, build, config, bindir, datadir = sys.argv[1:]


def run(*argv, **kwargs):
    return subprocess.run(argv, timeout=30, capture_output=True, text=True, **kwargs)


with TemporaryDirectory() as temporary:
    base = Path(temporary)
    prefix = base / "stage"
    install = [cmake, "--install", build, "--prefix", str(prefix)]
    if config:
        install.extend(("--config", config))
    result = run(*install)
    assert result.returncode == 0, result.stderr
    relocated = base / "relocated"
    prefix.rename(relocated)
    compiler = relocated / bindir / "optilearn"
    assets = relocated / datadir / "optilearn"

    source = base / "example.opt"
    source.write_text("int main() { return 7; }\n")
    result = run(compiler, "compile", source, cwd=base)
    assert result.returncode == 0, result.stderr
    assert "ret i32 7" in result.stdout, result.stdout

    # A reformatted model exercises the installed Python compatibility selector.
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from ml.contracts import CANDIDATES, FEATURES, canonical
    from ml.model import DIMENSIONS

    model = {"schema_version": 1, "feature_schema_version": 1, "candidates": CANDIDATES,
             "features": list(FEATURES), "training": {}, "parameters": {
                 "intercept": 7.0, "coefficients": [0.0] * DIMENSIONS,
                 "means": [0.0] * DIMENSIONS, "scales": [1.0] * DIMENSIONS,
             }}
    model["model_version"] = hashlib.sha256(canonical(model)).hexdigest()
    model_path = base / "model.json"
    model_path.write_text(json.dumps(model, indent=2))
    result = run(compiler, "compile", source, "--ml-guided", "--model", model_path,
                 "--report", cwd=base)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stderr.split("optilearn-report ", 1)[1])
    assert report["selector_backend"] == "python" and report["fallback_reason"] is None, report

    source.write_text("int main() { int a[2]; a[1] = read_int(); print_int(a[1]); return 0; }\n")
    executable = base / "example"
    result = run(compiler, "compile", source, "--emit-exe", executable, cwd=base)
    assert result.returncode == 0, result.stderr
    result = run(executable, input="-300\n", cwd=base)
    assert result.returncode == 0 and result.stdout == "-300\n", result

    config_path = assets / "config/pipelines.json"
    config_path.rename(config_path.with_suffix(".disabled"))
    result = run(compiler, "check", source, "--format", "json", cwd=base)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"schema_version": 1, "diagnostics": []}, result
    result = run(compiler, "compile", source, cwd=base)
    assert result.returncode != 0 and str(config_path) in result.stderr, result
