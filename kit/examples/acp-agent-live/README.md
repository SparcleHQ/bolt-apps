# acp-agent-live

> **Preview (coming in Bolt 0.1.186):** declarative `runtime: live` ACP agents are in active development on dev builds and are not in a public Bolt release yet. Schema fields and behavior may change before release.

Connects Bolt chat to a local ACP WebSocket agent using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/acp-agent-live --personal
./bolt-apps pack kit/examples/acp-agent-live --personal --version 1.0.1 --out acp-agent-live-1.0.1.boltpack
```
