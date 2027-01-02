import json
import tempfile
import unittest
from pathlib import Path

import tool


class MarkdownReportEscapingTest(unittest.TestCase):
    def test_event_ids_are_escaped_in_markdown_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            events = tmpdir / "events.json"
            db = tmpdir / "ledger.sqlite"
            report_md = tmpdir / "report.md"
            events.write_text(
                json.dumps([{"id": "evt|`odd`", "payload": {"ok": True}}]),
                encoding="utf-8",
            )

            counts, lines = tool.process(db, events)
            report = tool.build_report(events, counts, lines)
            tool.write_markdown_report(report_md, report)

            text = report_md.read_text(encoding="utf-8")
            self.assertIn("| `evt\\|\\`odd\\`` | accepted | 0 |", text)
            self.assertNotIn("| `evt|`odd`` | accepted | 0 |", text)


if __name__ == "__main__":
    unittest.main()
