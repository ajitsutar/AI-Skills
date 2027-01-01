"""Raw desk requests may narrow compiled imports only for their exact workflow."""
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


class DeskScopedTests(unittest.TestCase):
    @staticmethod
    def _probe(raw, missing=None, numpy="2.4.0", scipy="1.17.0"):
        calls = []

        def load(name):
            calls.append(name)
            if name == missing:
                raise ImportError("unavailable compiled module")
            return Mock(__version__=numpy if name == "numpy" else scipy)

        stream = StringIO()
        with patch.object(desk.importlib, "import_module", side_effect=load), redirect_stdout(stream):
            desk.probe(raw)
        return calls, json.loads(stream.getvalue())

    def test_requested_imports_and_no_generic_relaxation(self):
        basic = ["numpy.linalg", "numpy", "scipy.linalg", "scipy"]
        full = ["numpy.linalg", "numpy", "scipy.stats", "scipy.optimize", "scipy"]
        for raw in ("risk", "momentum", "revenue", "crossover", "factors", None, "unknown"):
            with self.subTest(raw=raw):
                calls, data = self._probe(raw)
                self.assertEqual(calls, full if raw in ("factors", None, "unknown") else basic)
                self.assertEqual(data.get("raw"), raw)
                self.assertTrue(all(item["ok"] for item in data["dependencies"].values()))

    def test_binary_errors_versions_and_zone_are_required(self):
        for raw, module in (("risk", "numpy.linalg"), ("crossover", "scipy.linalg"),
                            ("factors", "scipy.stats"), ("factors", "scipy.optimize")):
            with self.subTest(raw=raw, module=module):
                _, data = self._probe(raw, missing=module)
                self.assertEqual(data["dependencies"][module.split(".")[0]],
                                 {"ok": False, "error": "ImportError"})
        for name, version in (("numpy", "2.3.9"), ("numpy", "3.0.0"),
                              ("scipy", "1.16.9"), ("scipy", "2.0.0"), ("scipy", "1.17.0rc1")):
            with self.subTest(name=name, version=version):
                _, data = self._probe("momentum", **{name: version})
                self.assertFalse(data["dependencies"][name]["ok"])
        with patch("zoneinfo.ZoneInfo", side_effect=KeyError):
            _, data = self._probe("revenue")
        self.assertFalse(data["dependencies"]["America/New_York"]["ok"])

    def test_one_unambiguous_raw_request_or_no_process(self):
        for args in (["--raw", "risk"], ["--raw", "unknown", "-"], ["--raw", "risk", "-","--check"],
                     ["--raw", "risk", "--example", "risk"], ["--raw", "risk", "-", "--show-input"],
                     ["--raw", "risk", "-", "--raw=factors"], ["--raw=risk", "--raw", "risk", "-"],
                     ["--raw", "risk", "--json", "x", "--json"], ["--raw", "risk", "-", "other"],
                     ["--raw", "risk", "--", "--raw", "factors"], ["--raw", "risk", "--ex"],
                     ["--raw", "risk", "-c"], ["--raw", "risk", "--j", "-"],
                     ["--raw", "risk", "-", "--python", sys.executable, "--python", sys.executable]):
            with self.subTest(args=args), patch.object(subprocess, "run") as run, redirect_stderr(StringIO()), \
                    self.assertRaises(SystemExit) as error:
                desk.main(args)
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()

    def test_probe_failures_and_scope_mismatch_never_dispatch(self):
        _, valid = self._probe("risk")
        bad_zone = dict(valid, dependencies={**valid["dependencies"], "America/New_York": {"ok": False}})
        for change in ({"raw": None}, {"raw": "factors"}, {"python_ok": "True"},
                       {"prefix": "unexpected"}, {"dependencies": {}}, bad_zone,
                       {"dependencies": {**valid["dependencies"], "numpy": {"ok": 1}}}):
            payload = dict(valid, prefix=str(Path(sys.executable).parents[1]))
            payload.update(change)
            with self.subTest(change=change), patch.object(desk, "installed_python", return_value=Path(sys.executable)), \
                    patch.object(subprocess, "run", return_value=Mock(stdout=json.dumps(payload).encode())) as run, \
                    redirect_stderr(StringIO()) as error:
                self.assertEqual(desk.main(["--raw", "risk", "-"]), 2)
                self.assertEqual(json.loads(error.getvalue())["status"], "BLOCKED")
                run.assert_called_once()

    def test_request_goes_only_to_fixed_worker_after_isolated_probe(self):
        for name, path in (("factors", "-"), ("momentum", "research file.json")):
            _, payload = self._probe(name)
            with self.subTest(name=name), patch.object(desk, "WORKFLOW", Path(__file__).resolve()), \
                    patch.dict(os.environ, PYTHONPATH="ignored", VIRTUAL_ENV="ignored", PYTHONTZPATH="ignored"), \
                    patch.object(subprocess, "run", side_effect=[Mock(stdout=json.dumps(payload).encode()),
                                                                 Mock(returncode=17)]) as run:
                code = desk.main(["--python", sys.executable, "--json", "--raw", name, path])
            self.assertEqual(code, 17)
            probe, work = run.call_args_list
            prefix = [sys.executable, "-I", "-B", "-X", "utf8"]
            self.assertEqual(probe.args[0][:6], prefix + ["-c"])
            self.assertEqual(probe.args[0][-2:], [str(desk.SCRIPT), name])
            self.assertEqual(probe.kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(probe.kwargs["timeout"], 60)
            self.assertTrue(probe.kwargs["check"])
            env = probe.kwargs["env"]
            self.assertFalse({"PYTHONPATH", "VIRTUAL_ENV", "PYTHONTZPATH"} & env.keys())
            self.assertEqual(work.args[0], prefix + [str(Path(__file__).resolve()), "--raw", name, path, "--json"])
            self.assertEqual(work.kwargs, {"env": env})

    def test_real_isolated_probe_in_selected_interpreter(self):
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TMPDIR", "TEMP", "TMP") if k in os.environ}
        report = desk.runtime(Path(sys.executable), "explicit", env, raw="risk")
        self.assertEqual(report["status"], "READY", report)
        self.assertEqual(report["raw"], "risk")
        self.assertEqual(report["version"], sys.version.split()[0])
        self.assertEqual(set(report["dependencies"]), {"numpy", "scipy", "America/New_York"})


if __name__ == "__main__":
    unittest.main()
