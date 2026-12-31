"""The launcher must check the actual interpreter before handing it an input."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import desk


class DeskRuntimeTests(unittest.TestCase):
    def test_real_check_uses_explicit_python_without_workflow(self):
        cmd = [sys.executable, "-B", str(desk.SCRIPT), "--check", "--python", sys.executable]
        result = subprocess.run(cmd, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["source"]), ("READY", "explicit"))
        self.assertEqual(report["version"], sys.version.split()[0])
        self.assertEqual(set(report["dependencies"]), {"numpy", "scipy", "America/New_York"})
        for item in report["dependencies"].values():
            self.assertTrue(item["ok"])

    def test_relative_override_never_uses_path_or_falls_back(self):
        output = StringIO()
        with patch.object(desk, "installed_python") as auto, patch.object(subprocess, "run") as run, \
                redirect_stdout(output):
            self.assertEqual(desk.main(["--python", "python", "--check"]), 2)
        auto.assert_not_called()
        run.assert_not_called()
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "BLOCKED")
        self.assertIn("--python", report["next_step"])

    def test_unrelated_copy_does_not_search_for_interpreters(self):
        with patch.object(desk, "SCRIPT", Path(__file__).resolve()), \
                patch.object(Path, "is_file", side_effect=AssertionError):
            self.assertIsNone(desk.installed_python())

    def test_check_cannot_hide_an_input_or_start_a_workflow(self):
        for args in ([], ["--check", "-"], ["--check", "--example", "risk"], ["--check", "--json"]):
            with self.subTest(args=args), redirect_stderr(StringIO()), \
                    patch.object(subprocess, "run") as run, self.assertRaises(SystemExit) as error:
                desk.main(args)
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()

    def test_failed_import_old_version_and_missing_timezone(self):
        def load(name):
            if name == "scipy.optimize":
                raise ImportError("binary unavailable")
            return Mock(__version__="2.3.9")

        output = StringIO()
        with patch.object(desk.importlib, "import_module", side_effect=load), redirect_stdout(output):
            desk.probe()
        data = json.loads(output.getvalue())
        self.assertFalse(data["dependencies"]["numpy"]["ok"])
        self.assertEqual(data["dependencies"]["scipy"]["error"], "ImportError")

        with patch("zoneinfo.ZoneInfo", side_effect=KeyError), redirect_stdout(StringIO()) as missing:
            desk.probe()
        self.assertFalse(json.loads(missing.getvalue())["dependencies"]["America/New_York"]["ok"])

    def test_bad_probe_and_wrong_venv_cannot_dispatch(self):
        data = {"version": "3.12.0", "python_ok": True, "prefix": "different",
                "dependencies": {name: {"ok": True} for name in ("numpy", "scipy", "America/New_York")}}
        for response in (b"", b"{}", json.dumps(data).encode(), subprocess.TimeoutExpired([], 1)):
            with self.subTest(response=response), patch.object(desk, "installed_python", return_value=Path(sys.executable)), \
                    patch.object(subprocess, "run", side_effect=[response if isinstance(response, Exception)
                                                               else Mock(stdout=response)]) as run, \
                    redirect_stderr(StringIO()) as errors:
                self.assertEqual(desk.main(["--example", "risk"]), 2)
                self.assertEqual(json.loads(errors.getvalue())["status"], "BLOCKED")
                run.assert_called_once()

    def test_request_forwarding_is_isolated_and_preserves_stdio_and_exit_status(self):
        for request in (["-", "--json"], ["--example", "risk", "--show-input"], ["path with spaces.json"]):
            with self.subTest(request=request), patch.object(desk, "WORKFLOW", Path(__file__).resolve()), \
                    patch.dict(os.environ, PYTHONPATH="ignored", VIRTUAL_ENV="ignored", PYTHONTZPATH="ignored"), \
                    patch.object(desk, "runtime", return_value={"status": "READY"}) as check, \
                    patch.object(subprocess, "run", return_value=Mock(returncode=17)) as run:
                self.assertEqual(desk.main([*request, "--python", sys.executable]), 17)
                env = check.call_args.args[2]
                self.assertFalse({"PYTHONPATH", "VIRTUAL_ENV", "PYTHONTZPATH"} & env.keys())
                run.assert_called_once_with([sys.executable, "-I", "-B", "-X", "utf8",
                                             str(desk.WORKFLOW), *request], env=env)


if __name__ == "__main__":
    unittest.main()
