# acp-agent-live

> **Preview (coming in Bolt 0.1.186):** declarative `runtime: live` ACP agents are in active development on dev builds and are not in a public Bolt release yet. Schema fields and behavior may change before release.

Connects Bolt chat to a local ACP WebSocket agent using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Try it end to end locally

1. **Start the demo server** (listens on `127.0.0.1:18643` for ACP over WebSocket on `/acp`; or run `node demo-servers/start-all.mjs` to start all three demo servers together):

   ```sh
   node demo-servers/acp-agent.mjs
   ```

2. **Pack and install** (run `./bolt-apps keygen` once if you do not have a key yet), then drop the generated `.boltpack` into Bolt (`0.1.186` preview):

   ```sh
   ./bolt-apps lint kit/examples/acp-agent-live --personal
   ./bolt-apps pack kit/examples/acp-agent-live --personal
   ```

3. **Launch the chip:** open Bolt chat and run `/acp-agent-live`.

## Local endpoint setup

Start your local ACP WebSocket agent (or ACP-over-WebSocket bridge) listening on `ws://127.0.0.1:18643/acp` before opening `=acp-agent-live` in Bolt:

```sh
# needs-network
# Start your ACP WebSocket server on 127.0.0.1:18643 (path /acp), for example:
acp-ws-bridge --host 127.0.0.1 --port 18643 --path /acp
```

If your ACP WebSocket agent runs on a different loopback port or path, update `live.endpoint` in `utilities/acp-agent-live.yaml` (keeping `ws://` on loopback or `wss://` for remote endpoints, and avoiding Bolt's reserved ports `13017-13027` and `15432-15441`).

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/acp-agent-live --personal
./bolt-apps pack kit/examples/acp-agent-live --personal --version 1.0.1 --out acp-agent-live-1.0.1.boltpack
```
