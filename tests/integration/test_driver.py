"""Check the CLI, diagnostics, and executable behavior across LLVM pipelines."""

import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import unittest

DRIVER = str(pathlib.Path(sys.argv.pop(1)).resolve())
ROOT = pathlib.Path(__file__).resolve().parents[2]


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
        for arg, expected in [("--help", "--emit-exe"), ("--version", "OptiLearn 0.1.0")]:
            with self.subTest(arg=arg):
                result = self.run_driver(arg)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)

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

    def test_invalid_sources_do_not_publish_output(self):
        for source, expected in [
            ("int main() {\n return @; }", "invalid source byte"),
            ("int main() {\n return 1 }", "syntax error"),
            ("int main() {\n return missing; }", "undeclared variable"),
            ("int main() {\n return 1 / (4 - 4); }", "division or remainder by zero"),
            ("int main() { int x = 1; }", "does not return on every path"),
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


if __name__ == "__main__":
    unittest.main()
