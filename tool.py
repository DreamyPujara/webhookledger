#!/usr/bin/env python3
"""Offline webhook idempotency demo using SQLite."""
import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS webhook_events (
  event_id TEXT PRIMARY KEY,
  payload_hash TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  replay_count INTEGER NOT NULL DEFAULT 0
);
"""


def canonical_payload(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def payload_hash(payload):
    return hashlib.sha256(canonical_payload(payload).encode("utf-8")).hexdigest()


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


def record_event(conn, event):
    event_id = event.get("id")
    if not isinstance(event_id, str) or not event_id:
        raise ValueError("each event needs a non-empty string 'id'")
    payload = event.get("payload")
    h = payload_hash(payload)
    body = canonical_payload(payload)
    with conn:
        row = conn.execute(
            "SELECT payload_hash, replay_count FROM webhook_events WHERE event_id=?",
            (event_id,),
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO webhook_events(event_id,payload_hash,payload_json) VALUES(?,?,?)",
                (event_id, h, body),
            )
            return "accepted", 0
        if row[0] == h:
            conn.execute(
                "UPDATE webhook_events SET replay_count=replay_count+1 WHERE event_id=?",
                (event_id,),
            )
            return "replayed", row[1] + 1
        return "conflict", row[1]


def load_events(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("events file must be a JSON list")
    return data


def process(db_path, events_path):
    counts = {"accepted": 0, "replayed": 0, "conflict": 0}
    lines = []
    with connect(db_path) as conn:
        for event in load_events(events_path):
            status, replays = record_event(conn, event)
            counts[status] += 1
            lines.append({"id": event.get("id"), "status": status, "replay_count": replays})
    return counts, lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="Record synthetic webhooks in a local idempotency ledger.")
    parser.add_argument("events", help="JSON list of {'id': str, 'payload': any} events")
    parser.add_argument("--db", default="webhookledger.sqlite", help="SQLite database path")
    args = parser.parse_args(argv)
    try:
        counts, lines = process(args.db, args.events)
    except (OSError, json.JSONDecodeError, sqlite3.Error, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(json.dumps(line, sort_keys=True))
    print(json.dumps({"metrics": counts}, sort_keys=True))
    return 1 if counts["conflict"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
