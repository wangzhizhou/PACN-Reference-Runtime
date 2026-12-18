"""Loopback-only HTTP test transport for the PACN reference runtime."""
from __future__ import annotations

import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import CONTRACT_VERSIONS, IMPLEMENTATION_ID, PROFILE

_state_lock = threading.Lock()
_application_processing_count = 0


def compatibility_error(request: object) -> dict | None:
    if not isinstance(request, dict):
        return {"category": "invalid_request", "phase": "request_validation"}
    if set(request) - {"profile", "contract_versions"}:
        return {"category": "unsupported_contract", "phase": "contract_compatibility"}
    profile = request.get("profile")
    versions = request.get("contract_versions")
    if profile != PROFILE or versions != CONTRACT_VERSIONS:
        return {"category": "unsupported_contract", "phase": "contract_compatibility"}
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "PACN-Reference-Runtime"
    sys_version = ""

    def log_message(self, fmt: str, *args: object) -> None:
        # Keep the local test process quiet; protocol evidence is returned explicitly.
        return

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> object:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("invalid content length")
        if length < 0 or length > 64 * 1024:
            raise ValueError("request body exceeds local test limit")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("malformed JSON") from exc

    def do_GET(self) -> None:
        if self.path == "/v1/discovery":
            self._json(200, {
                "implementation_id": IMPLEMENTATION_ID,
                "profile": PROFILE,
                "contract_versions": CONTRACT_VERSIONS,
            })
            return
        if self.path == "/__test__/evidence":
            with _state_lock:
                count = _application_processing_count
            self._json(200, {"application_processing_count": count})
            return
        self._json(404, {"error": {"category": "invalid_request", "phase": "request_validation"}})

    def do_POST(self) -> None:
        global _application_processing_count
        if self.path == "/__test__/reset":
            try:
                self._read_json()
            except ValueError:
                self._json(400, {"error": {"category": "invalid_request", "phase": "request_validation"}})
                return
            with _state_lock:
                _application_processing_count = 0
            self._json(200, {"reset": True})
            return

        if self.path != "/v1/protected":
            self._json(404, {"error": {"category": "invalid_request", "phase": "request_validation"}})
            return
        try:
            request = self._read_json()
        except ValueError:
            self._json(400, {"error": {"category": "invalid_request", "phase": "request_validation"}})
            return

        # Contract compatibility is checked before the application handler.
        error = compatibility_error(request)
        if error is not None:
            self._json(415, {"error": error})
            return

        with _state_lock:
            _application_processing_count += 1
            processing_number = _application_processing_count
        self._json(200, {
            "outcome": "accepted",
            "application_processing_number": processing_number,
        })


class LoopbackServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)
    if args.host not in {"127.0.0.1", "::1", "localhost"}:
        parser.error("reference runtime is restricted to loopback interfaces")
    server = LoopbackServer((args.host, args.port), Handler)
    host, port = server.server_address[:2]
    print(json.dumps({"host": host, "port": port}), flush=True)
    try:
        server.serve_forever(poll_interval=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
