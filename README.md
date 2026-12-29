# webhookledger

Small offline CLI for developers who need to test webhook retry handling without a server or network calls.

## User problem

Webhook providers may retry the same event. A receiver should accept the first payload, treat exact retries as safe replays, and flag a reused event id with different payload content as a conflict.

## Demo

```bash
python tool.py examples/events.json --db demo.sqlite
```

Output is JSON Lines, one decision per event plus final metrics. Exit code is `0` when no conflicts are seen and `1` when any conflict is detected.

## Event format

A JSON file containing a list of synthetic events:

```json
[{"id":"evt_1","payload":{"amount":1200}}]
```

## Metrics

The final line reports counts for:

- `accepted`: first time this event id was stored
- `replayed`: same event id and same canonical payload hash
- `conflict`: same event id but different payload hash

## Tradeoffs

- Uses SQLite transactions and a primary key, but it is a local demo, not a production webhook receiver.
- Payloads are canonicalized JSON before hashing so object key order does not create false conflicts.
- Only one capability is included: idempotency classification. Signature checks, HTTP handling, retention, and multi-worker load tests are non-goals for this first version.

## AI assistance and limitations

This code and documentation were generated with AI assistance. Review before reuse. The project uses only Python standard-library modules and performs no network calls.
