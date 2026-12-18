#!/usr/bin/env python3
"""Run PACN's pinned conformance runner and assert the MVP-CONF-004 slice."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pacn-dir", type=Path, required=True)
    args = parser.parse_args()
    pacn = args.pacn_dir.resolve()
    runner_dir = pacn / "tools" / "conformance"
    fixture_dir = pacn / "fixtures" / "mvp-v1"
    adapter = Path(__file__).resolve().parents[1] / "pacn_reference_runtime" / "adapter.py"
    command = [
        sys.executable, "-m", "pacn_conformance.runner", "run", str(fixture_dir),
        "--adapter", sys.executable, str(adapter),
    ]
    result = subprocess.run(command, cwd=runner_dir, capture_output=True, text=True, timeout=45)
    if not result.stdout.strip():
        print(result.stderr, file=sys.stderr)
        return 1
    report = json.loads(result.stdout)
    fixture_results = report.get("fixture_results", [])
    by_id = {x.get("fixture_id"): x for x in fixture_results if isinstance(x, dict)}
    fixture = by_id.get("PACN-MVP-MVP-CONF-004")
    if fixture is None or fixture.get("status") != "pass" or fixture.get("executed") is not True:
        print(json.dumps(report, indent=2), file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        return 1

    # Only CONF-004 is in this Runtime's authorized implementation scope. The other
    # package fixtures must remain explicitly unexecuted errors, never false passes.
    expected_unimplemented = {
        "PACN-MVP-MVP-CONF-005",
        "PACN-MVP-MVP-CONF-011",
        "PACN-MVP-MVP-CONF-015",
    }
    if any(by_id.get(fid, {}).get("status") != "error"
           or by_id.get(fid, {}).get("executed") is not False
           for fid in expected_unimplemented):
        print(json.dumps(report, indent=2), file=sys.stderr)
        return 1
    if report.get("executed_fixture_count") != 1:
        print(json.dumps(report, indent=2), file=sys.stderr)
        return 1

    # The package deliberately pins all 536 mandatory requirements. A passing first
    # slice must therefore remain incomplete, never claim full conformance.
    if report.get("overall_result") != "incomplete":
        print(json.dumps(report, indent=2), file=sys.stderr)
        return 1
    print(json.dumps({
        "mvp_conf_004": fixture["status"],
        "executed_fixture_count": report.get("executed_fixture_count"),
        "overall_result": report["overall_result"],
        "package_digest": report["package_digest"],
        "implementation": report.get("implementation"),
        "runner_exit_code": result.returncode,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
