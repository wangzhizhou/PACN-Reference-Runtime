"""JSONL Adapter: drives a separate local PACN reference runtime process."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pacn_reference_runtime import CONTRACT_VERSIONS, IMPLEMENTATION_ID, PROFILE  # noqa: E402


class AdapterFailure(RuntimeError):
    pass


class Adapter:
    def __init__(self) -> None:
        self.process: subprocess.Popen[str] | None = None
        self.base_url: str | None = None
        self.fixture_id: str | None = None

    def start(self) -> None:
        if self.process is not None:
            return
        env = os.environ.copy()
        old_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + old_path if old_path else "")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "pacn_reference_runtime.server", "--host", "127.0.0.1", "--port", "0"],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            text=True,
            encoding="utf-8",
        )
        assert self.process.stdout is not None
        ready = self.process.stdout.readline()
        try:
            data = json.loads(ready)
            host, port = data["host"], int(data["port"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            self.stop()
            raise AdapterFailure("runtime did not provide a valid ready record") from exc
        if host not in {"127.0.0.1", "::1"} or not 1 <= port <= 65535:
            self.stop()
            raise AdapterFailure("runtime bound outside the permitted loopback test boundary")
        self.base_url = f"http://{host}:{port}"

    def stop(self) -> None:
        process, self.process = self.process, None
        self.base_url = None
        if process is None:
            return
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
        if process.stdout:
            process.stdout.close()

    def http(self, method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
        if self.base_url is None:
            raise AdapterFailure("runtime is not running")
        body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json"} if body is not None else {},
        )
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AdapterFailure(f"runtime protocol request failed: {exc}") from exc

    def evidence_count(self) -> int:
        status, body = self.http("GET", "/__test__/evidence")
        if status != 200 or not isinstance(body.get("application_processing_count"), int):
            raise AdapterFailure("test evidence endpoint returned an invalid response")
        return body["application_processing_count"]

    def describe(self) -> dict:
        return {
            "implementation_id": IMPLEMENTATION_ID,
            "build": os.environ.get("GITHUB_SHA", "local-working-tree"),
            "profile": PROFILE,
            "contract_versions": CONTRACT_VERSIONS,
        }

    def reset(self, arguments: dict) -> dict:
        self.start()
        fixture_id = arguments.get("fixture_id")
        if not isinstance(fixture_id, str) or not fixture_id:
            raise AdapterFailure("reset requires fixture_id")
        status, body = self.http("POST", "/__test__/reset", {
            "fixture_id": fixture_id,
            "deterministic_context": arguments.get("deterministic_context", {}),
        })
        if status != 200 or body.get("reset") is not True:
            raise AdapterFailure("runtime reset failed")
        self.fixture_id = fixture_id
        return {"reset": True, "fixture_id": fixture_id, "isolated": True}

    def run_vector(self, arguments: dict) -> dict:
        fixture = arguments.get("fixture")
        if not isinstance(fixture, dict):
            raise AdapterFailure("run_vector requires fixture")
        fixture_id = fixture.get("fixture_id")
        if fixture_id != self.fixture_id:
            raise AdapterFailure("fixture was not reset before execution")
        sequence = fixture.get("input", {}).get("sequence")
        if not isinstance(sequence, list):
            raise AdapterFailure("fixture sequence is missing")

        case_results: list[dict[str, Any]] = []
        discovery_checks_passed = True
        for case in sequence:
            case_id = case.get("case_id")
            action = case.get("action")
            if action == "discover_then_protected_request":
                discovery_status, discovery = self.http("GET", "/v1/discovery")
                declared = case.get("discovery", {})
                expected_profile = declared.get("expected_profile")
                expected_versions = declared.get("expected_contract_versions")
                if (discovery_status != 200 or discovery.get("profile") != expected_profile
                        or discovery.get("contract_versions") != expected_versions):
                    discovery_checks_passed = False
                before = self.evidence_count()
                request_status, response = self.http("POST", "/v1/protected", case.get("request", {}))
            elif action == "protected_request":
                discovery = None
                discovery_status = None
                before = self.evidence_count()
                request_status, response = self.http("POST", "/v1/protected", case.get("request", {}))
            else:
                raise AdapterFailure(f"unsupported fixture action: {action!r}")
            after = self.evidence_count()
            processed = after > before
            if request_status == 200:
                outcome = response.get("outcome", "unknown")
                error_category = None
            else:
                outcome = "rejected"
                error = response.get("error", {})
                error_category = error.get("category")
            observed: dict[str, Any] = {
                "case_id": case_id,
                "outcome": outcome,
                "application_processing": processed,
            }
            if error_category is not None:
                observed["error_category"] = error_category
            case_results.append(observed)

        return {
            "fixture_id": fixture_id,
            "status": "pass" if discovery_checks_passed else "fail",
            "executed": True,
            "actual": {"case_results": case_results},
            "state_changes": [],
        }

    def dispatch(self, operation: str, arguments: dict) -> dict:
        if operation == "describe":
            return self.describe()
        if operation == "reset":
            return self.reset(arguments)
        if operation == "run_vector":
            return self.run_vector(arguments)
        if operation == "shutdown":
            self.stop()
            return {"shutdown": True}
        raise AdapterFailure(f"unsupported adapter operation: {operation}")


def main() -> int:
    adapter = Adapter()
    for line in sys.stdin:
        try:
            request = json.loads(line)
            request_id = request.get("request_id")
            if request.get("protocol_version") != "1.0" or not isinstance(request_id, str):
                raise AdapterFailure("invalid Adapter protocol request")
            result = adapter.dispatch(request.get("operation"), request.get("arguments", {}))
            response = {"request_id": request_id, "result": result}
        except Exception as exc:  # Adapter protocol must return an error, never fake a result.
            response = {"request_id": locals().get("request_id"), "error": {"message": str(exc)}}
        sys.stdout.write(json.dumps(response, separators=(",", ":"), sort_keys=True) + "\n")
        sys.stdout.flush()
    adapter.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
