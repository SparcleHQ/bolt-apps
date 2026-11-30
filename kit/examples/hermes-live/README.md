# hermes-live

Connects Bolt chat to a local Hermes OpenAI-compatible SSE server using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/hermes-live --personal
./bolt-apps pack kit/examples/hermes-live --personal --version 1.0.1 --out hermes-live-1.0.1.boltpack
```
