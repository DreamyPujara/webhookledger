import json
import tempfile
import unittest
from pathlib import Path

import tool


class ReportTests(unittest.TestCase):
    def test_reports_are_deterministic_and_include_limitations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events = root / "events.json"
            db = root / "ledger.sqlite"
            report_json = root / "report.json"
            report_md = root / "report.md"
            events.write_text(json.dumps([
                {"id": "evt_a", "payload": {"amount": 10, "currency": "USD"}},
                {"id": "evt_a", "payload": {"currency": "USD", "amount": 10}},
                {"id": "evt_a", "payload": {"amount": 11, "currency": "USD"}},
            ]), encoding="utf-8")

            code = tool.main([
                str(events), "--db", str(db),
                "--report-json", str(report_json),
                "--report-md", str(report_md),
            ])

            self.assertEqual(code, 1)
            data = json.loads(report_json.read_text(encoding="utf-8"))
            self.assertEqual(data["metrics"], {"accepted": 1, "replayed": 1, "conflict": 1})
            self.assertEqual(
                [item["status"] for item in data["decisions"]],
                ["accepted", "replayed", "conflict"],
            )
            self.assertIn("limitations", data)
            self.assertEqual(
                report_json.read_text(encoding="utf-8"),
                json.dumps(data, indent=2, sort_keys=True) + "\n",
            )
            markdown = report_md.read_text(encoding="utf-8")
            self.assertIn("# webhookledger demo report", markdown)
            self.assertIn("| `evt_a` | conflict | 1 |", markdown)
            self.assertIn("No HTTP server", markdown)


if __name__ == "__main__":
    unittest.main()
