import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tool


class WebhookLedgerTests(unittest.TestCase):
    def test_replay_uses_canonical_payload_and_conflict_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "ledger.sqlite"
            events = Path(d) / "events.json"
            events.write_text(json.dumps([
                {"id": "evt_1", "payload": {"a": 1, "b": 2}},
                {"id": "evt_1", "payload": {"b": 2, "a": 1}},
                {"id": "evt_1", "payload": {"a": 1, "b": 3}},
            ]), encoding="utf-8")

            counts, lines = tool.process(db, events)

            self.assertEqual(counts, {"accepted": 1, "replayed": 1, "conflict": 1})
            self.assertEqual([line["status"] for line in lines], ["accepted", "replayed", "conflict"])
            with sqlite3.connect(db) as conn:
                row = conn.execute("SELECT replay_count, payload_json FROM webhook_events WHERE event_id='evt_1'").fetchone()
            self.assertEqual(row[0], 1)
            self.assertEqual(row[1], '{"a":1,"b":2}')

    def test_cli_reports_conflict_with_exit_code_one(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "ledger.sqlite"
            events = Path(d) / "events.json"
            events.write_text(json.dumps([
                {"id": "evt_2", "payload": {"ok": True}},
                {"id": "evt_2", "payload": {"ok": False}},
            ]), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "tool.py", str(events), "--db", str(db)],
                text=True, capture_output=True, check=False,
            )

            self.assertEqual(result.returncode, 1)
            output = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual(output[-1], {"metrics": {"accepted": 1, "conflict": 1, "replayed": 0}})
            self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
