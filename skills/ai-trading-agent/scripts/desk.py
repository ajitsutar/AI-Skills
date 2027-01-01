"""Run one offline desk request with a trusted local Python environment."""
import os
import sys

# Start Python with -I yourself if the launcher's startup environment is
# untrusted. Python can already have executed startup hooks before this file.
if __name__ == "__main__" and not sys.flags.isolated:
    command = [sys.executable, "-I", "-B", __file__, *sys.argv[1:]]
    if os.name == "nt":
        # Use the OS argument quoting in subprocess and wait for the child.
        sys.path[:] = [os.path.dirname(os.__file__), os.path.join(sys.base_prefix, "DLLs")]
        import subprocess
        sys.exit(subprocess.call(command))
    os.execv(sys.executable, command)

import argparse
import importlib
import json
from pathlib import Path
import re
import subprocess

SCRIPT = Path(__file__).resolve()
WORKFLOW = SCRIPT.with_name("desk_workflow.py")
SKILL = "ai-trading-agent"
FLAGS = ["-I", "-B", "-X", "utf8"]
RAW_LINEAR = ("risk", "revenue", "momentum", "crossover")
RAW_WORKFLOWS = (*RAW_LINEAR, "factors")
FIX = ("Select a trusted Python 3.12 environment with --python ABSOLUTE_PATH. "
       "Check requirements.txt and America/New_York zone data, then repeat --check.")


def installed_python():
    """Only consider the fixed virtual environment for a standard installation."""
    try:
        if os.name == "posix":
            import pwd
            home = Path(pwd.getpwuid(os.getuid()).pw_dir)
        else:
            home = Path.home()
        host = home / ".codex"
        if SCRIPT.parent != host / "skills" / SKILL / "scripts":
            return None
        env = host / "venvs" / SKILL
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        config = env / "pyvenv.cfg"
        if not config.is_file() or not python.is_file():
            return None
        for path in (host, env.parent, env, config, python.parent, python):
            if path.resolve(strict=True) != path:
                return None
            if os.name == "posix":
                info = path.stat()
                if info.st_uid != os.getuid() or info.st_mode & 0o022:
                    return None
        return python
    except (KeyError, OSError, RuntimeError):
        return None


def probe(raw=None):
    """Check actual compiled imports in the selected, isolated interpreter."""
    dependencies = {}
    # Only the explicitly listed raw workflows have a narrower dependency set.
    # All prepared jobs, --check and factors require the full numerical stack.
    scipy_modules = ("scipy.linalg",) if raw in RAW_LINEAR else ("scipy.stats", "scipy.optimize")
    for name, modules, minimum, maximum in (("numpy", ("numpy.linalg",), (2, 4), 3),
                                            ("scipy", scipy_modules, (1, 17), 2)):
        try:
            for module in modules:
                importlib.import_module(module)
            version = importlib.import_module(name).__version__
            match = re.fullmatch(r"(\d+)\.(\d+)(?:\.\d+)*(?:\.post\d+)?(?:\+\S+)?", version)
            ok = bool(match and minimum <= tuple(map(int, match.groups())) < (maximum,))
            dependencies[name] = {"version": version, "ok": ok}
        except Exception as exc:
            dependencies[name] = {"error": type(exc).__name__, "ok": False}
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo("America/New_York")
        dependencies["America/New_York"] = {"ok": True}
    except Exception as exc:
        dependencies["America/New_York"] = {"error": type(exc).__name__, "ok": False}
    data = {"version": sys.version.split()[0], "prefix": sys.prefix,
            "python_ok": sys.version_info >= (3, 11), "dependencies": dependencies}
    if raw is not None:
        data["raw"] = raw
    print(json.dumps(data))


def runtime(python, source, env, *, raw=None):
    report = {"status": "BLOCKED", "source": source, "python": str(python),
              "version": None, "dependencies": {}, "next_step": FIX}
    try:
        if not python.is_absolute() or not python.is_file() or (
                os.name == "nt" and python.suffix.lower() != ".exe"):
            report["error"] = "Expected an absolute path to a trusted Python executable."
            return report
        # Keep the executable spelling to preserve explicitly selected venv symlinks.
        argv = [str(python), *FLAGS, "-c",
                "import runpy, sys; runpy.run_path(sys.argv[1])['probe'](*sys.argv[2:])", str(SCRIPT)]
        if raw is not None:
            argv.append(raw)
            report["raw"] = raw
        child = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=60, check=True)
        data = json.loads(child.stdout)
        report.update(version=data["version"], dependencies=data["dependencies"])
        if data.get("raw") != raw:
            report["error"] = "Unexpected runtime probe scope."
        elif source == "installed" and Path(data["prefix"]) != python.parents[1]:
            report["error"] = "Unexpected virtual environment prefix."
        elif data["python_ok"] is not True:
            report["error"] = "Python 3.11 or newer required. Python 3.12 recommended."
        elif not all(data["dependencies"][key]["ok"] is True for key in ("numpy", "scipy", "America/New_York")):
            report["error"] = "Need numpy>=2.4,<3, scipy>=1.17,<2 and America/New_York."
        else:
            report.update(status="READY", next_step="Run scripts/desk.py --example risk with this interpreter.")
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError) as exc:
        report["error"] = "Python runtime check failed (" + type(exc).__name__ + ")."
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
        usage="%(prog)s [--python ABSOLUTE_PATH] (--check | [--raw NAME] INPUT.json | --example NAME) [--json] [--show-input]",
        epilog="Examples: risk, factors, revenue, momentum, crossover. --show-input is for examples only.")
    parser.add_argument("--python", action="append", help="Absolute path to a trusted Python interpreter")
    parser.add_argument("--check", action="store_true", help="Check only the desk runtime and print JSON")
    parser.add_argument("--raw", action="append", choices=RAW_WORKFLOWS,
                        help="Analyze a raw request for the named workflow. Use - for stdin.")
    args, request = parser.parse_known_args(argv)
    if args.raw:
        inputs = [item for item in request if item != "--json"]
        if (args.check or len(args.raw) != 1 or len(args.python or []) > 1 or request.count("--json") > 1
                or len(inputs) != 1 or not inputs[0] or (inputs[0] != "-" and inputs[0].startswith("-"))):
            parser.error("Use --raw NAME with one input path or - and optional --json.")
        # Rebuild from the single checked selector. No other workflow flags pass through.
        request = ["--raw", args.raw[0], inputs[0]] + (["--json"] if "--json" in request else [])
    args.python = args.python[-1] if args.python else None
    if (args.check and request) or (not args.check and not request):
        parser.error("Use --check alone or supply an input or example.")
    python = installed_python() if args.python is None else Path(args.python)
    source = "explicit" if args.python is not None else "installed" if python else "current"
    python = python or Path(sys.executable)
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TMPDIR", "TEMP", "TMP") if k in os.environ}
    report = (runtime(python, source, env, raw=args.raw[0]) if args.raw
              else runtime(python, source, env))
    if args.check or report["status"] != "READY":
        print(json.dumps(report), file=sys.stdout if args.check else sys.stderr)
        return 0 if report["status"] == "READY" else 2
    try:
        if not WORKFLOW.is_file() or WORKFLOW.resolve(strict=True) != WORKFLOW:
            parser.error("Restore desk_workflow.py from the trusted skill package.")
        return subprocess.run([str(python), *FLAGS, str(WORKFLOW), *request], env=env).returncode
    except (OSError, RuntimeError):
        parser.error("Cannot start the workflow. Verify the skill installation and rerun --check.")


if __name__ == "__main__":
    sys.exit(main())
