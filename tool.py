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
MAX_EVENT_ID_LENGTH = 200


def canonical_payload(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


def payload_hash(payload):
    return hashlib.sha256(canonical_payload(payload).encode("utf-8")).hexdigest()


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


def validate_event(event, index=None):
    where = f"event {index}" if index is not None else "event"
    if not isinstance(event, dict):
        raise ValueError(f"{where} must be a JSON object")
    event_id = event.get("id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError(f"{where} needs a non-empty string 'id'")
    if len(event_id) > MAX_EVENT_ID_LENGTH:
        raise ValueError(f"{where} 'id' is too long; max {MAX_EVENT_ID_LENGTH} characters")
    if "payload" not in event:
        raise ValueError(f"{where} needs a 'payload' field")
    try:
        canonical_payload(event["payload"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{where} payload must be finite JSON data: {exc}") from exc


def record_event(conn, event):
    validate_event(event)
    event_id = event["id"]
    payload = event["payload"]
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
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"events file is not valid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}") from exc
    if not isinstance(data, list):
        raise ValueError("events file must be a JSON list")
    for index, event in enumerate(data):
        validate_event(event, index)
    return data


def process(db_path, events_path):
    counts = {"accepted": 0, "replayed": 0, "conflict": 0}
    lines = []
    events = load_events(events_path)
    with connect(db_path) as conn:
        for event in events:
            status, replays = record_event(conn, event)
            counts[status] += 1
            lines.append({"id": event["id"], "status": status, "replay_count": replays})
    return counts, lines


def build_report(events_path, counts, lines):
    return {
        "source": str(events_path),
        "event_count": len(lines),
        "metrics": counts,
        "decisions": lines,
        "assumptions": [
            "Synthetic events are processed in file order on one local SQLite database.",
            "Payload equality is based on canonical JSON, so object key order is ignored.",
        ],
        "limitations": [
            "No HTTP server, signature verification, retention policy, or multi-worker load model.",
            "The report is a demo artifact, not an audit log for production webhooks.",
        ],
    }


def write_json_report(path, report):
    Path(path).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def markdown_table_cell(value):
    return str(value).replace("\\", "\\\\").replace("`", "\\`").replace("|", "\\|")


def write_markdown_report(path, report):
    rows = ["| id | status | replay_count |", "| --- | --- | ---: |"]
    for item in report["decisions"]:
        event_id = markdown_table_cell(item["id"])
        rows.append(f"| `{event_id}` | {item['status']} | {item['replay_count']} |")
    metrics = report["metrics"]
    text = "\n".join([
        "# webhookledger demo report",
        "",
        f"Source: `{report['source']}`",
        "",
        f"Metrics: accepted={metrics['accepted']}, replayed={metrics['replayed']}, conflict={metrics['conflict']}",
        "",
        *rows,
        "",
        "## Assumptions and limitations",
        "",
        *[f"- {value}" for value in report["assumptions"] + report["limitations"]],
        "",
    ])
    Path(path).write_text(text, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Record synthetic webhooks in a local idempotency ledger.")
    parser.add_argument("events", help="JSON list of {'id': str, 'payload': any} events")
    parser.add_argument("--db", default="webhookledger.sqlite", help="SQLite database path")
    parser.add_argument("--report-json", help="write a deterministic JSON summary report")
    parser.add_argument("--report-md", help="write a deterministic Markdown summary report")
    args = parser.parse_args(argv)
    try:
        counts, lines = process(args.db, args.events)
        if args.report_json or args.report_md:
            report = build_report(args.events, counts, lines)
            if args.report_json:
                write_json_report(args.report_json, report)
            if args.report_md:
                write_markdown_report(args.report_md, report)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(json.dumps(line, sort_keys=True))
    print(json.dumps({"metrics": counts}, sort_keys=True))
    return 1 if counts["conflict"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
