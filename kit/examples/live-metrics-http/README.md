# live-metrics-http

Polls a local telemetry server (`GET http://127.0.0.1:18644/api/metrics`, JSON array path `services`) every `5` seconds into a live dashboard surface with no local script.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/live-metrics-http --personal
./bolt-apps pack kit/examples/live-metrics-http --personal --version 1.0.1 --out live-metrics-http-1.0.1.boltpack
```
