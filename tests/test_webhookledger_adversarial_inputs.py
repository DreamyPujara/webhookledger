import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

import tool


class AdversarialInputTests(unittest.TestCase):
    def write_events(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "events.json"
        path.write_text(text, encoding="utf-8")
        return path

    def test_empty_event_list_is_valid_boundary(self):
        path = self.write_events("[]")
        db = Path(path.parent) / "ledger.sqlite"
        counts, lines = tool.process(db, path)
        self.assertEqual({"accepted": 0, "replayed": 0, "conflict": 0}, counts)
        self.assertEqual([], lines)

    def test_malformed_json_error_is_actionable(self):
        path = self.write_events('[{"id":"evt_1","payload":}')
        with self.assertRaisesRegex(ValueError, "not valid JSON.*line 1 column"):
            tool.load_events(path)

    def test_rejects_non_object_event_with_index(self):
        path = self.write_events('[{"id":"evt_ok","payload":{}}, 3]')
        with self.assertRaisesRegex(ValueError, "event 1 must be a JSON object"):
            tool.load_events(path)

    def test_rejects_blank_or_overlong_ids(self):
        blank = self.write_events('[{"id":"   ","payload":{}}]')
        with self.assertRaisesRegex(ValueError, "event 0 needs a non-empty string 'id'"):
            tool.load_events(blank)
        long_id = "e" * (tool.MAX_EVENT_ID_LENGTH + 1)
        path = self.write_events(json.dumps([{"id": long_id, "payload": {}}]))
        with self.assertRaisesRegex(ValueError, "id' is too long"):
            tool.load_events(path)

    def test_rejects_missing_payload_before_opening_ledger(self):
        path = self.write_events('[{"id":"evt_missing"}]')
        db = Path(path.parent) / "ledger.sqlite"
        with self.assertRaisesRegex(ValueError, "event 0 needs a 'payload' field"):
            tool.process(db, path)
        self.assertFalse(db.exists())

    def test_rejects_non_finite_payload_numbers(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript(tool.SCHEMA)
        with self.assertRaisesRegex(ValueError, "finite JSON data"):
            tool.record_event(conn, {"id": "evt_nan", "payload": {"amount": math.nan}})


if __name__ == "__main__":
    unittest.main()
