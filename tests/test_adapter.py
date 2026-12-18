from __future__ import annotations

import unittest
from unittest.mock import patch

from pacn_reference_runtime.adapter import Adapter, AdapterFailure


class AdapterDescriptionTests(unittest.TestCase):
    def test_describe_reports_values_from_runtime_discovery(self) -> None:
        adapter = Adapter()
        discovery = {
            "implementation_id": "independent-runtime:test-build",
            "profile": {"id": "pacn:test-profile", "version": "7.2.1"},
            "contract_versions": {"Node": "7.2.1"},
        }
        with patch.object(adapter, "start") as start, patch.object(
            adapter, "http", return_value=(200, discovery)
        ) as http:
            result = adapter.describe()

        start.assert_called_once_with()
        http.assert_called_once_with("GET", "/v1/discovery")
        self.assertEqual(result["implementation_id"], discovery["implementation_id"])
        self.assertEqual(result["profile"], discovery["profile"])
        self.assertEqual(result["contract_versions"], discovery["contract_versions"])
        self.assertIn("build", result)

    def test_describe_rejects_invalid_runtime_discovery(self) -> None:
        adapter = Adapter()
        with patch.object(adapter, "start"), patch.object(
            adapter, "http", return_value=(200, {"profile": {}, "contract_versions": {}})
        ):
            with self.assertRaises(AdapterFailure):
                adapter.describe()


if __name__ == "__main__":
    unittest.main()
