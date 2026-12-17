"""Run selected public verification cases and record reproducibility evidence."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITES = json.loads(Path(__file__).with_name("suites.json").read_text(encoding="utf-8"))


def command(args):
    return subprocess.check_output(args, cwd=ROOT, text=True, stderr=subprocess.STDOUT, timeout=30).strip()


def solver_details(name):
    if name == "elmer":
        from elmerstudio.core.elmer import elmer_version, find_elmer

        inst = find_elmer()
        return {"version": elmer_version(inst), "source": inst.source, "executable": inst.solver} if inst else None
    from elmerstudio.core.backends.openfoam.install import find_openfoam

    inst = find_openfoam()
    if inst:
        return {"version": inst.version, "distribution": inst.describe(), "root": inst.root}
    return None


def results(path):
    cases = []
    for test in ET.parse(path).getroot().iter("testcase"):
        metrics = [json.loads(p.get("value")) for p in test.findall("properties/property")
                   if p.get("name") == "verification_measurement"]
        if (skip := test.find("skipped")) is not None:
            status, detail = "unexpected_skip", skip.get("message")
        elif (error := test.find("error")) is not None:
            status, detail = "software_error", error.get("message")
        elif (failure := test.find("failure")) is not None:
            status = "numerical_failure" if any(not m["within_tolerance"] for m in metrics) else "test_failure"
            detail = failure.get("message")
        elif any(not m["within_tolerance"] for m in metrics):
            status, detail = "numerical_failure", "Recorded measurement exceeded its tolerance"
        else:
            status, detail = "passed", None
        cases.append({"class": test.get("classname"), "name": test.get("name"), "seconds": float(test.get("time", 0)),
                      "status": status, "detail": detail, "measurements": metrics})
    return cases


def verify(args, summary):
    suite = SUITES[args.suite]
    missing = [name for name in suite.get("packages", []) if not importlib.util.find_spec(name)]
    if missing:
        summary.update(status="missing_dependency", detail=f"Required Python package(s): {', '.join(missing)}")
        return 1
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from elmerstudio.core.optical_native import compiler_path, library_path

    if suite["solvers"] and sys.platform != "linux":
        summary.update(status="unsupported_configuration", detail="Hosted solver suites require Linux.")
        return 1
    summary["solvers"] = {name: solver_details(name) for name in suite["solvers"]}
    missing = [name for name, details in summary["solvers"].items() if not details]
    if suite["solvers"] and shutil.which("mpiexec"):
        summary["mpi"] = command(["mpiexec", "--version"]).splitlines()[0]
    if missing:
        summary.update(status="missing_dependency", detail=f"Required solver(s): {', '.join(missing)}")
        return 1
    try:
        compiler = compiler_path()
    except RuntimeError as exc:
        summary.update(status="missing_dependency", detail=str(exc))
        return 1
    summary["compiler"] = command([str(compiler), "--version"]).splitlines()[0]
    kernel = library_path()
    if kernel.is_file():
        with kernel.open("rb") as stream:
            summary["kernel_sha256"] = hashlib.sha256(stream.read()).hexdigest()

    report = args.output / "junit.xml"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", ELMERSTUDIO_TEST_REQUIRE=",".join(suite["solvers"]), ELMERSTUDIO_SKIP_BUDGET="0")
    with (args.output / "pytest.log").open("w", encoding="utf-8") as log:
        invocation = [sys.executable, "-m", "pytest", "-v", "-rs", "-o", "junit_family=xunit1",
                      "--junitxml", str(report), *suite["tests"]]
        with subprocess.Popen(invocation, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              encoding="utf-8", errors="replace") as process:
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
            code = process.wait()
    summary["pytest_exit"] = code
    summary["cases"] = results(report) if report.is_file() else []
    if not summary["cases"]:
        summary["status"] = "software_error"
    elif code or any(case["status"] != "passed" for case in summary["cases"]):
        summary["status"] = "failed"
    else:
        summary["status"] = "passed"
    return int(summary["status"] != "passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=SUITES)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = {"schema": 1, "suite": args.suite, "commit": command(["git", "rev-parse", "HEAD"]), "python": sys.version,
               "platform": platform.platform(), "dependencies": {
                   d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}}
    try:
        code = verify(args, summary)
    except (OSError, subprocess.SubprocessError, ET.ParseError, ValueError) as exc:
        summary.update(status="software_error", detail=str(exc))
        code = 1
    (args.output / "verification.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"{args.suite}: {summary['status']} ({args.output / 'verification.json'})", flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
