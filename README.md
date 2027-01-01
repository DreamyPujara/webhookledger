# webhookledger

Small offline CLI for developers who need to test webhook retry handling without a server or network calls.

## User problem

Webhook providers may retry the same event. A receiver should accept the first payload, treat exact retries as safe replays, and flag a reused event id with different payload content as a conflict.

## Demo

```bash
python tool.py examples/events.json --db demo.sqlite --report-json report.json --report-md report.md
```

Output is JSON Lines, one decision per event plus final metrics. Exit code is `0` when no conflicts are seen, `1` when any conflict is detected, and `2` for malformed input, report-write errors, or storage errors. Optional reports are deterministic summaries for the same run.

## Event format

A JSON file containing a list of synthetic event objects:

```json
[{"id":"evt_1","payload":{"amount":1200}}]
```

Each event needs a non-blank string `id` of at most 200 characters and an explicit `payload` containing finite JSON data. Empty lists are valid and produce zero metrics. Invalid JSON, non-object events, missing payloads, blank ids, overlong ids, and non-finite numbers are rejected before ledger writes.

## Metrics

The final line reports counts for `accepted`, `replayed`, and `conflict`. JSON and Markdown reports also include ordered per-event decisions, assumptions, and limitations.

## Tradeoffs and non-goals

SQLite transactions and a primary key make the local demo deterministic, but this is not a production webhook receiver. Payloads are canonicalized JSON before hashing so object key order does not create false conflicts. Signature checks, HTTP handling, retention, and multi-worker load tests are non-goals.

## AI assistance and limitations

This code and documentation were generated with AI assistance. Review before reuse. The project uses only Python standard-library modules and performs no network calls.
