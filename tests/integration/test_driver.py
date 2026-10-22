"""Check the actual scaffold CLI contract, including failures and side effects."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

DRIVER = str(pathlib.Path(sys.argv.pop(1)).resolve())


class DriverContract(unittest.TestCase):
    def run_driver(self, *args, cwd=None):
        return subprocess.run([DRIVER, *args], capture_output=True, text=True, cwd=cwd, check=False)

    def test_help_and_version(self):
        for arg, expected in [("--help", "compilation is not implemented"),
                              ("--version", "OptiLearn 0.1.0 (scaffold)")]:
            with self.subTest(arg=arg):
                result = self.run_driver(arg)
                self.assertEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout)
                self.assertEqual(result.stderr, "")

    def test_bad_arguments(self):
        for args in [(), ("--unknown",), ("compile",)]:
            with self.subTest(args=args):
                result = self.run_driver(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("invalid arguments", result.stderr)

    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_driver("compile", "missing.opt", cwd=directory)
            self.assertEqual(result.returncode, 1)
            self.assertIn("regular file", result.stderr)

    def test_existing_source_is_not_claimed_compiled(self):
        with tempfile.TemporaryDirectory() as directory:
            source = pathlib.Path(directory) / "space in name.opt"
            source.write_text("int main() { return 0; }\n")
            result = self.run_driver("compile", str(source), cwd=directory)
            self.assertEqual(result.returncode, 1)
            self.assertIn("not implemented", result.stderr)
            self.assertEqual(list(pathlib.Path(directory).iterdir()), [source])


if __name__ == "__main__":
    unittest.main()
