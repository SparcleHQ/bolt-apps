# live-pulse-ws

Connects to a local keep-alive WebSocket feed (`ws://127.0.0.1:18644/ws`) on a live dashboard surface using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/live-pulse-ws --personal
./bolt-apps pack kit/examples/live-pulse-ws --personal --version 1.0.1 --out live-pulse-ws-1.0.1.boltpack
```
