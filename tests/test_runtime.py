from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RuntimeIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.process = subprocess.Popen(
            [sys.executable, "-m", "pacn_reference_runtime.server", "--host", "127.0.0.1", "--port", "0"],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert cls.process.stdout is not None
        ready = json.loads(cls.process.stdout.readline())
        cls.base = f"http://{ready['host']}:{ready['port']}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.process.terminate()
        try:
            cls.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=2)

    def request(self, method: str, path: str, payload: dict | None = None):
        data = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"} if data else {})
        try:
            with urllib.request.urlopen(req, timeout=2) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def setUp(self) -> None:
        self.request("POST", "/__test__/reset", {})

    def test_discovery_declares_exact_mvp_profile(self) -> None:
        status, body = self.request("GET", "/v1/discovery")
        self.assertEqual(status, 200)
        self.assertEqual(body["profile"], {"id": "pacn:mvp-protocol-v1", "version": "0.1.0"})
        self.assertEqual(len(body["contract_versions"]), 9)

    def test_exact_supported_versions_reach_application(self) -> None:
        from pacn_reference_runtime import CONTRACT_VERSIONS, PROFILE
        status, body = self.request("POST", "/v1/protected", {
            "profile": PROFILE, "contract_versions": CONTRACT_VERSIONS,
        })
        self.assertEqual(status, 200)
        self.assertEqual(body["outcome"], "accepted")
        _, evidence = self.request("GET", "/__test__/evidence")
        self.assertEqual(evidence["application_processing_count"], 1)

    def test_unsupported_profile_is_rejected_before_application(self) -> None:
        from pacn_reference_runtime import CONTRACT_VERSIONS
        status, body = self.request("POST", "/v1/protected", {
            "profile": {"id": "pacn:mvp-protocol-v2", "version": "2.0.0"},
            "contract_versions": CONTRACT_VERSIONS,
        })
        self.assertEqual(status, 415)
        self.assertEqual(body["error"]["category"], "unsupported_contract")
        _, evidence = self.request("GET", "/__test__/evidence")
        self.assertEqual(evidence["application_processing_count"], 0)

    def test_unknown_required_semantic_field_is_rejected_before_application(self) -> None:
        from pacn_reference_runtime import CONTRACT_VERSIONS, PROFILE
        status, body = self.request("POST", "/v1/protected", {
            "profile": PROFILE,
            "contract_versions": CONTRACT_VERSIONS,
            "required_semantic_feature": "pacn:future-required-feature",
        })
        self.assertEqual(status, 415)
        self.assertEqual(body["error"]["category"], "unsupported_contract")
        self.assertEqual(body["error"]["phase"], "contract_compatibility")
        _, evidence = self.request("GET", "/__test__/evidence")
        self.assertEqual(evidence["application_processing_count"], 0)

    def test_unsupported_required_node_contract_is_rejected_before_application(self) -> None:
        from pacn_reference_runtime import CONTRACT_VERSIONS, PROFILE
        versions = dict(CONTRACT_VERSIONS)
        versions["Node"] = "9.0.0"
        status, body = self.request("POST", "/v1/protected", {
            "profile": PROFILE, "contract_versions": versions,
        })
        self.assertEqual(status, 415)
        self.assertEqual(body["error"]["category"], "unsupported_contract")
        _, evidence = self.request("GET", "/__test__/evidence")
        self.assertEqual(evidence["application_processing_count"], 0)

    def test_unsupported_required_contract_is_rejected_before_application(self) -> None:
        from pacn_reference_runtime import CONTRACT_VERSIONS, PROFILE
        versions = dict(CONTRACT_VERSIONS)
        versions["Task"] = "9.0.0"
        status, body = self.request("POST", "/v1/protected", {
            "profile": PROFILE, "contract_versions": versions,
        })
        self.assertEqual(status, 415)
        self.assertEqual(body["error"]["category"], "unsupported_contract")
        _, evidence = self.request("GET", "/__test__/evidence")
        self.assertEqual(evidence["application_processing_count"], 0)

    def test_missing_required_contract_is_rejected_before_application(self) -> None:
        from pacn_reference_runtime import CONTRACT_VERSIONS, PROFILE
        versions = dict(CONTRACT_VERSIONS)
        del versions["Artifact"]
        status, body = self.request("POST", "/v1/protected", {
            "profile": PROFILE, "contract_versions": versions,
        })
        self.assertEqual(status, 415)
        self.assertEqual(body["error"]["category"], "unsupported_contract")
        _, evidence = self.request("GET", "/__test__/evidence")
        self.assertEqual(evidence["application_processing_count"], 0)

    def test_non_loopback_bind_is_rejected(self) -> None:
        process = subprocess.run(
            [sys.executable, "-m", "pacn_reference_runtime.server", "--host", "0.0.0.0", "--port", "0"],
            cwd=ROOT, capture_output=True, text=True, timeout=3,
        )
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("loopback", process.stderr)


if __name__ == "__main__":
    unittest.main()
