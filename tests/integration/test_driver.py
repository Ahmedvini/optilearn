"""Check the CLI, diagnostics, and executable behavior across LLVM pipelines."""

import hashlib
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import unittest

DRIVER = str(pathlib.Path(sys.argv.pop(1)).resolve())
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ml.contracts import CANDIDATES, FEATURES, canonical, digest_bytes
from ml.model import DIMENSIONS


class DriverContract(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = pathlib.Path(directory.name)
        self.source = self.directory / "source with spaces.opt"
        self.output = self.directory / "output with spaces"

    def run_driver(self, *args, env=None):
        return subprocess.run(
            [DRIVER, *args], capture_output=True, text=True, cwd=self.directory,
            env=env, timeout=20, check=False,
        )

    def test_help_and_version(self):
        help_result = self.run_driver("--help")
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("--emit-exe", help_result.stdout)

        version = self.run_driver("--version")
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertRegex(version.stdout, r"^OptiLearn [0-9]+\.[0-9]+\.[0-9]+\n$")
        expected = os.environ.get("OPTILEARN_EXPECTED_VERSION")
        if expected is not None:
            self.assertEqual(version.stdout, f"OptiLearn {expected}\n")

    def test_bad_arguments(self):
        for args in [(), ("--unknown",), ("compile",), ("compile", "a.opt", "--emit-ir")]:
            with self.subTest(args=args):
                result = self.run_driver(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("invalid arguments", result.stderr)

    def test_missing_source(self):
        result = self.run_driver("compile", "missing.opt")
        self.assertEqual(result.returncode, 1)
        self.assertIn("regular file", result.stderr)

    def test_check_reports_ranges_for_file_and_stdin(self):
        source = "int main() {\r\n\treturn missing;\r\n}"
        self.source.write_bytes(source.encode())
        expected = {
            "schema_version": 1, "diagnostics": [{
                "severity": "error", "message": "undeclared variable 'missing'",
                "range": {
                    "start": {"line": 2, "column": 9, "offset": source.index("missing")},
                    "end": {"line": 2, "column": 16, "offset": source.index("missing") + 7},
                },
            }],
        }
        from_file = self.run_driver("check", self.source, "--format", "json")
        from_stdin = subprocess.run(
            [DRIVER, "check", "--format", "json", "-"], input=source,
            capture_output=True, text=True, cwd=self.directory, timeout=10,
        )
        for result in (from_file, from_stdin):
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(json.loads(result.stdout), expected)
        text_result = self.run_driver("check", self.source)
        self.assertEqual(text_result.returncode, 1)
        self.assertIn(f"{self.source}:2:9: error: undeclared variable", text_result.stderr)
        self.assertEqual(text_result.stdout, "")

    def test_check_validates_without_backend(self):
        self.source.write_text("int main() { int a[2]; a[1] = read_int(); return a[1]; }")
        result = self.run_driver(
            "check", self.source, "--format", "json", env=dict(os.environ, PATH=""),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"schema_version": 1, "diagnostics": []})
        for args in [(), ("--format",), ("--format", "xml", "-"),
                     ("-", "--emit-exe", "out"), ("-", self.source)]:
            result = self.run_driver("check", *args)
            self.assertEqual(result.returncode, 2)
            self.assertIn("invalid arguments", result.stderr)

    def test_emit_deterministic_ir(self):
        self.source.write_text("int main() { return 42; }\n")
        first = self.run_driver("compile", self.source)
        second = self.run_driver("compile", self.source, "--emit-ir", self.output)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("ret i32 42", first.stdout)
        self.assertEqual(first.stdout, self.output.read_text())

    def test_compile_and_run(self):
        examples = [
            ((ROOT / "benchmarks/sources/sum.opt").read_text(), 5050),
            ("int main() { return choose(12); } "
             "int choose(int n) { if (n >= 10) { return 42; } else return 1; }", 42),
            ("int power(int n) { if (n == 0) return 1; return 2 * power(n - 1); } "
             "int main() { int r = power(7); { int r = r + 1; } return r + (-7 % 3); }", 127),
            ("int main() { return (2147483647 + 1) == -2147483648; }", 1),
            ("int divide(int n, int d) { return n / d; } "
             "int main() { return divide(-7, 3); }", -2),
            ("int main() { int sum = 0; int i = 99; "
             "for (int i = 0; i < 5; i = i + 1) { "
             "  if (i == 1) continue; "
             "  int j = 0; while (j < 6) { "
             "    j = j + 1; if (j == 2) continue; if (j == 4) break; sum = sum + i + j; "
             "  } if (i == 3) break; "
             "} return sum + i; }", 121),
            ("int main() { int i = 0; for (; ; i = i + 1) { if (i == 4) break; } "
             "for (i = 0; i < 6; ) { i = i + 2; continue; } return i; }", 6),
            ("int main() { while (1) { for (;;) { break; } return 41; } return 0; }", 41),
            ("int print_int(int n) { return n + 1; } "
             "int read_int(int n) { return print_int(n); } "
             "int main() { print_int(5); return read_int(6); }", 7),
        ]
        for pipeline in ("O1", "O2", "O3"):
            for source, semantic_result in examples:
                with self.subTest(pipeline=pipeline, source=source):
                    self.source.write_text(source)
                    result = self.run_driver(
                        "compile", self.source, "--pipeline", pipeline, "--emit-exe", self.output,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    executed = subprocess.run([self.output], capture_output=True, timeout=5, check=False)
                    self.assertEqual(executed.returncode, semantic_result & 255)
                    self.assertEqual(executed.stdout, b"")

    def test_dynamic_division_traps(self):
        for pipeline in ("O1", "O2", "O3"):
            for expression in ("f(7,0)", "f(-2147483648,-1)"):
                with self.subTest(pipeline=pipeline, expression=expression):
                    self.source.write_text("int f(int n,int d){return n%d;}"
                                           f"int main(){{return {expression};}}")
                    result = self.run_driver(
                        "compile", self.source, "--pipeline", pipeline, "--emit-exe", self.output,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    executed = subprocess.run([self.output], capture_output=True, timeout=5,
                                              check=False, cwd=self.directory)
                    self.assertIn(-executed.returncode, (signal.SIGILL, signal.SIGTRAP))

    def test_arrays_and_integer_io(self):
        self.source.write_text(
            "int main() { int values[3]; values[read_int()] = read_int(); "
            "print_int(values[0]); print_int(values[1]); print_int(values[2]); "
            "for (int i = 0; i < 2; i = i + 1) { "
            "  int values[1]; print_int(values[0]); values[0] = 9; "
            "} return print_int(read_int()) == 2147483647; }"
        )
        for pipeline in CANDIDATES:
            with self.subTest(pipeline=pipeline):
                result = self.run_driver(
                    "compile", self.source, "--pipeline", pipeline, "--emit-exe", self.output,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                executed = subprocess.run(
                    [self.output], input=" 1\n-2147483648\t+2147483647", text=True,
                    capture_output=True, timeout=5, cwd=self.directory,
                )
                self.assertEqual(executed.returncode, 1, executed.stderr)
                self.assertEqual(executed.stderr, "")
                self.assertEqual(executed.stdout, "0\n-2147483648\n0\n0\n0\n2147483647\n")
                for index in ("-1", "3"):
                    executed = subprocess.run(
                        [self.output], input=f"{index} 0 0", text=True, capture_output=True,
                        timeout=5, cwd=self.directory,
                    )
                    self.assertIn(-executed.returncode, (signal.SIGILL, signal.SIGTRAP))
                for invalid in ("", "-", "3x", "2147483648", "-2147483649", "9" * 40):
                    executed = subprocess.run(
                        [self.output], input=invalid, text=True, capture_output=True,
                        timeout=5, cwd=self.directory,
                    )
                    self.assertGreater(executed.returncode, 0)
                    self.assertIn("optilearn: read_int", executed.stderr)

    def test_print_char_and_game_of_life(self):
        source = ROOT / "examples/game_of_life.opt"
        result = self.run_driver("compile", source, "--pipeline", "O2",
                                 "--emit-exe", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        executed = subprocess.run([self.output], capture_output=True, text=True,
                                  timeout=5, cwd=self.directory, check=False)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        generations = []
        current = {(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)}
        for generation in range(6):
            generations.append(f"G{generation}\n" + "".join(
                "".join("O" if (r, c) in current else "." for c in range(10)) + "\n"
                for r in range(10)))
            neighbors = {}
            for r in range(10):
                for c in range(10):
                    neighbors[(r, c)] = sum(
                        (r + dr, c + dc) in current
                        for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                        if (dr, dc) != (0, 0)
                        and 0 <= r + dr < 10 and 0 <= c + dc < 10
                    )
            current = {(r, c) for (r, c), count in neighbors.items()
                       if count == 3 or (count == 2 and (r, c) in current)}
        self.assertEqual(executed.stdout, "".join(generations))

    def test_game_of_life_reference_patterns(self):
        template = (ROOT / "examples/game_of_life.opt").read_text()
        glider_seed = "current[1] = 1;\n  current[12] = 1;\n  current[20] = 1;\n  current[21] = 1;\n  current[22] = 1;"
        patterns = {
            "block": {(1, 1), (1, 2), (2, 1), (2, 2)},
            "blinker": {(4, 3), (4, 4), (4, 5)},
            "dies out": {(5, 5)},
            "new births": {(4, 4), (4, 5), (5, 4)},
        }
        for name, seed in patterns.items():
            with self.subTest(pattern=name):
                assignments = "\n  ".join(
                    f"current[{row * 10 + col}] = 1;" for row, col in sorted(seed)
                )
                source = self.directory / f"{name.replace(' ', '_')}.opt"
                source.write_text(template.replace(glider_seed, assignments))
                result = self.run_driver("compile", source, "--pipeline", "O2",
                                         "--emit-exe", self.output)
                self.assertEqual(result.returncode, 0, result.stderr)
                executed = subprocess.run([self.output], capture_output=True, text=True,
                                          timeout=5, cwd=self.directory, check=False)
                self.assertEqual(executed.returncode, 0, executed.stderr)

                expected = []
                cells = set(seed)
                for generation in range(6):
                    expected.append(f"G{generation}\n" + "".join(
                        "".join("O" if (r, c) in cells else "." for c in range(10)) + "\n"
                        for r in range(10)))
                    following = set()
                    for r in range(10):
                        for c in range(10):
                            count = sum(
                                (r + dr, c + dc) in cells
                                for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                                if (dr, dc) != (0, 0)
                                and 0 <= r + dr < 10 and 0 <= c + dc < 10
                            )
                            if count == 3 or (count == 2 and (r, c) in cells):
                                following.add((r, c))
                    cells = following
                self.assertEqual(executed.stdout, "".join(expected))

    def test_print_char_semantics(self):
        self.source.write_text(
            "int main() { print_char(65); print_char(10); return 0; }"
        )
        result = self.run_driver("compile", self.source, "--emit-exe", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        executed = subprocess.run([self.output], capture_output=True, text=True, check=False)
        self.assertEqual((executed.returncode, executed.stdout), (0, "A\n"))
        self.source.write_text("int main() { print_char(128); return 0; }")
        result = self.run_driver("compile", self.source, "--emit-exe", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        executed = subprocess.run([self.output], capture_output=True, text=True, check=False)
        self.assertNotEqual(executed.returncode, 0)
        self.assertIn("print_char expected an ASCII code", executed.stderr)

    def test_dynamic_array_reads_trap(self):
        self.source.write_text(
            "int main() { int a[2]; print_int(a[read_int()]); return 0; }"
        )
        for pipeline in CANDIDATES:
            result = self.run_driver(
                "compile", self.source, "--pipeline", pipeline, "--emit-exe", self.output,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            executed = subprocess.run(
                [self.output], input="2", text=True, capture_output=True,
                timeout=5, cwd=self.directory,
            )
            self.assertIn(-executed.returncode, (signal.SIGILL, signal.SIGTRAP))

    def test_invalid_sources_do_not_publish_output(self):
        for source, expected in [
            ("int main() {\n return @; }", "invalid source byte"),
            ("int main() {\n return 1 }", "syntax error"),
            ("int main() {\n return missing; }", "undeclared variable"),
            ("int main() {\n return 1 / (4 - 4); }", "division or remainder by zero"),
            ("int main() { int x = 1; }", "does not return on every path"),
            ("int main() { break; return 0; }", "break must be inside a loop"),
            ("int main() { if (1) continue; return 0; }", "continue must be inside a loop"),
            ("int main() { for (int i = 0; i < 1; i = i+1) {} return i; }", "undeclared variable"),
            ("int main() { for (; 1; int x = 1) break; return 0; }", "syntax error"),
            ("int main() { int a[0]; return 0; }", "array length"),
            ("int main() { int a[2147483648]; return 0; }", "array length"),
            ("int main() { int a[2]; return a[1 - 2]; }", "array index is out of bounds"),
            ("int main() { int a[2]; a[2] = 3; return 0; }", "array index is out of bounds"),
            ("int main() { int a[2]; return a; }", "requires an index"),
            ("int main() { int a[2]; a = 5; return 0; }", "requires an index"),
            ("int main() { int x = 3; return x[0]; }", "cannot index scalar"),
            ("int main() { read_int(1); return 0; }", "wrong argument count"),
            ("int main() { print_int(); return 0; }", "wrong argument count"),
        ]:
            with self.subTest(source=source):
                self.source.write_text(source)
                result = self.run_driver("compile", self.source, "--emit-exe", self.output)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"{self.source}:", result.stderr)
                self.assertIn(expected, result.stderr)
                self.assertFalse(self.output.exists())

    def test_pipeline_and_backend_failures_preserve_files(self):
        self.source.write_text("int main() { return 7; }")
        self.output.write_text("existing output")
        result = self.run_driver("compile", self.source, "--pipeline", "default<O2>")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown pipeline", result.stderr)
        result = self.run_driver(
            "compile", self.source, "--emit-exe", self.output, env=dict(os.environ, PATH=""),
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("clang-18 was not found", result.stderr)
        self.assertEqual(self.output.read_text(), "existing output")
        result = self.run_driver("compile", self.source, "--emit-ir", self.source)
        self.assertEqual(result.returncode, 1)
        self.assertIn("refers to the source file", result.stderr)
        result = self.run_driver("compile", self.source, "--emit-ir", self.directory / "missing" / "out")
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot stage output", result.stderr)

    def test_features_and_config_validation(self):
        self.source.write_text("int main() { int x = 5; return x + 1; }")
        feature_result = self.run_driver("features", self.source)
        self.assertEqual(feature_result.returncode, 0, feature_result.stderr)
        record = json.loads(feature_result.stdout)
        self.assertEqual(record["program_id"], hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(record["features"], dict.fromkeys(FEATURES, 0) | {
            "functions": 1, "basic_blocks": 1, "instructions": 5,
            "int_add": 1, "loads": 1, "stores": 1,
        })
        config = self.directory / "unsafe.json"
        candidate_config = json.loads((ROOT / "config/pipelines.json").read_text())
        candidate_config["candidates"][1]["llvm_pipeline"] = "default<O2>,print"
        config.write_text(json.dumps(candidate_config))
        result = self.run_driver("compile", self.source, "--config", config, "--ml-guided")
        self.assertEqual(result.returncode, 1)
        self.assertIn("invalid pipeline config", result.stderr)

    def model_file(self, o1_coefficient=-1.0):
        model = {
            "schema_version": 1, "feature_schema_version": 1,
            "candidates": CANDIDATES, "features": list(FEATURES), "training": {},
            "parameters": {"intercept": 7.0, "coefficients": [0.0] * DIMENSIONS,
                           "means": [0.0] * DIMENSIONS, "scales": [1.0] * DIMENSIONS},
        }
        model["parameters"]["coefficients"][len(FEATURES)] = o1_coefficient
        model["model_version"] = digest_bytes(canonical(model))
        path = self.directory / "model with spaces.json"
        path.write_bytes(canonical(model) + b"\n")
        return path, model["model_version"]

    def report(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        prefix = "optilearn-report "
        return json.loads(next(line[len(prefix):] for line in result.stderr.splitlines()
                               if line.startswith(prefix)))

    def test_ml_guided_and_baseline_modes(self):
        self.source.write_text("int main() { return 42; }")
        model, version = self.model_file()
        observed = self.run_driver("compile", self.source, "--ml-guided", "--model", model,
                                   "--emit-exe", self.output, "--report")
        report = self.report(observed)
        self.assertEqual(report["pipeline"], "O1")
        self.assertEqual(report["model_version"], version)
        self.assertEqual(report["selector_backend"], "native")
        self.assertEqual(report["decision_reason"], "gain_meets_threshold")
        self.assertGreater(report["predicted_gain_pct"], 5)
        self.assertGreaterEqual(report["selector_ns"], report["inference_ns"])
        self.assertGreater(report["inference_ns"], 0)
        self.assertIsNone(report["fallback_reason"])

        reference = self.report(self.run_driver(
            "compile", self.source, "--ml-guided", "--model", model,
            "--selector", ROOT / "ml/selector.py", "--report",
        ))
        self.assertEqual(reference["selector_backend"], "python")
        self.assertEqual(reference["pipeline"], report["pipeline"])
        self.assertAlmostEqual(reference["predicted_runtime_ns"], report["predicted_runtime_ns"])

        no_python = self.report(self.run_driver(
            "compile", self.source, "--ml-guided", "--model", model, "--report",
            env=dict(os.environ, PATH=""),
        ))
        self.assertEqual(no_python["selector_backend"], "native")
        self.assertEqual(no_python["pipeline"], "O1")

        model.write_text(json.dumps(json.loads(model.read_text()), indent=2))
        reformatted = self.report(self.run_driver("compile", self.source, "--ml-guided",
                                                  "--model", model, "--report"))
        self.assertEqual(reformatted["selector_backend"], "python")
        self.assertEqual(reformatted["pipeline"], "O1")
        self.assertEqual(subprocess.run([self.output], timeout=5, check=False).returncode, 42)

        baseline = self.report(self.run_driver("compile", self.source, "--report",
                                               env=dict(os.environ, PATH="")))
        self.assertEqual(baseline["pipeline"], "O2")
        self.assertEqual(baseline["selector_ns"], 0)
        self.assertIsNone(baseline["fallback_reason"])

        self.source.write_text("int main() { return missing; }")
        self.output.unlink()
        invalid = self.run_driver("compile", self.source, "--ml-guided", "--model", model,
                                  "--emit-exe", self.output)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("undeclared variable", invalid.stderr)
        self.assertFalse(self.output.exists())

    def test_selector_keeps_o2_for_small_and_tied_gains(self):
        self.source.write_text("int main() { return 42; }")
        for coefficient, reason in [(0.0, "o2_fastest"), (-0.01, "gain_below_threshold")]:
            model, _ = self.model_file(coefficient)
            native, python = [
                self.report(self.run_driver("compile", self.source, "--ml-guided",
                                            "--model", model, "--report", *selector))
                for selector in [(), ("--selector", ROOT / "ml/selector.py")]
            ]
            for observed in (native, python):
                self.assertEqual(observed["pipeline"], "O2")
                self.assertIsNone(observed["fallback_reason"])
                self.assertEqual(observed["decision_reason"], reason)
                values = observed["predictions_ns"]
                expected = 100 * (values["O2"] - min(values.values())) / values["O2"]
                self.assertAlmostEqual(observed["predicted_gain_pct"], expected)
                self.assertLess(expected, 5)
                self.assertEqual(observed["predicted_runtime_ns"], values["O2"])
            for candidate in CANDIDATES:
                self.assertAlmostEqual(native["predictions_ns"][candidate],
                                       python["predictions_ns"][candidate])

    def test_ml_rejects_incompatible_bounded_responses(self):
        self.source.write_text("int main() { return 42; }")
        model, _ = self.model_file()
        substitute = self.directory / "selector.py"
        valid_response = {
            "schema_version": 1, "feature_schema_version": 1, "candidates": CANDIDATES,
            "selected_pipeline": "O1", "inference_time_ns": 0, "predicted_runtime_ns": 1.0,
            "model_version": "0" * 64,
        }
        incompatible_responses = [
            {"selected_pipeline": "O0"}, {"predicted_runtime_ns": 0},
            {"feature_schema_version": 2}, {"candidates": ["O1", "O2"]},
            {"model_version": "unknown"}, {"inference_time_ns": -1},
            {"schema_version": 1.0}, {"inference_time_ns": 9.223372036854776e18},
            {"predictions_ns": {"O1": 1.0, "O2": 2.0}},
            {"predictions_ns": {"O1": 2.0, "O2": 2.0, "O3": 3.0}},
            {"predictions_ns": {"O1": 1.0, "O2": 0.0, "O3": 3.0}},
        ]
        substitute.write_text(f"print({json.dumps(valid_response)!r})")
        legacy = self.report(self.run_driver(
            "compile", self.source, "--ml-guided", "--model", model,
            "--selector", substitute, "--report",
        ))
        self.assertEqual(legacy["pipeline"], "O1")
        self.assertEqual(legacy["decision_reason"], "custom_selector")
        self.assertIsNone(legacy["predictions_ns"])
        scripts = [
            ("print('not JSON')", "invalid selector response"),
            ("print('x' * 20000)", "selector response exceeds 16 KiB"),
            ("import time; time.sleep(20)", "selector timed out"),
            ("raise SystemExit(4)", "selector process failed"),
        ] + [
            (f"print({json.dumps(valid_response | response)!r})", "incompatible selector response")
            for response in incompatible_responses
        ]
        for script, expected in scripts:
            with self.subTest(script=script):
                substitute.write_text(script)
                result = self.run_driver("compile", self.source, "--ml-guided", "--model", model,
                                         "--selector", substitute, "--report")
                observed = self.report(result)
                self.assertEqual(observed["pipeline"], "O2")
                self.assertEqual(observed["fallback_reason"], expected)
                self.assertIn("ret i32 42", result.stdout)
        model.write_text("[]")
        bad_model = self.run_driver("compile", self.source, "--ml-guided", "--model", model, "--report")
        self.assertEqual(self.report(bad_model)["fallback_reason"], "invalid or incompatible model")
        missing = self.run_driver("compile", self.source, "--ml-guided",
                                  "--model", self.directory / "absent.json", "--report")
        self.assertEqual(self.report(missing)["fallback_reason"], "model file is missing")

    def test_native_selector_rejects_bad_schema_and_predictions(self):
        self.source.write_text("int main() { return 42; }")
        model_path, _ = self.model_file()
        trained = json.loads(model_path.read_text())
        del trained["model_version"]
        for change, reason in (
            ({"schema_version": 1.0}, "invalid or incompatible model"),
            ({"parameters": trained["parameters"] | {"intercept": 10000.0}},
             "invalid predicted runtime"),
        ):
            with self.subTest(reason=reason):
                model = trained | change
                model["model_version"] = digest_bytes(canonical(model))
                model_path.write_bytes(canonical(model) + b"\n")
                result = self.run_driver("compile", self.source, "--ml-guided", "--model",
                                         model_path, "--report", env=dict(os.environ, PATH=""))
                observed = self.report(result)
                self.assertEqual(observed["pipeline"], "O2")
                self.assertEqual(observed["selector_backend"], "native")
                self.assertEqual(observed["fallback_reason"], reason)

    def test_ml_unavailable_python_or_temp_directory_uses_baseline(self):
        self.source.write_text("int main() { return 42; }")
        model, _ = self.model_file()
        for env, expected in (
            (dict(os.environ, PATH=""), "cannot launch Python selector"),
            (dict(os.environ, TMPDIR=str(self.directory / "missing")), "cannot stage selector request"),
        ):
            with self.subTest(expected=expected):
                result = self.run_driver("compile", self.source, "--ml-guided", "--model", model,
                                         "--selector", ROOT / "ml/selector.py", "--report", env=env)
                observed = self.report(result)
                self.assertEqual(observed["pipeline"], "O2")
                self.assertEqual(observed["fallback_reason"], expected)
                self.assertIn("ret i32 42", result.stdout)


if __name__ == "__main__":
    unittest.main()
