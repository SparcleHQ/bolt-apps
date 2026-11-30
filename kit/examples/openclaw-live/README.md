# openclaw-live

Connects Bolt chat to a local OpenClaw WebSocket JSON-RPC endpoint on loopback port `18789` using `runtime: live` with no local scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/openclaw-live --personal
./bolt-apps pack kit/examples/openclaw-live --personal --version 1.0.1 --out openclaw-live-1.0.1.boltpack
```
