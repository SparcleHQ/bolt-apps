# openclaw-live

Connects Bolt chat to a local OpenClaw WebSocket JSON-RPC endpoint on loopback port `18789` using `runtime: live` with no local scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Local endpoint setup

Start your local OpenClaw WebSocket JSON-RPC gateway on loopback port `18789` before opening `=openclaw-live` in Bolt:

```sh
# needs-network
openclaw gateway run --bind loopback --port 18789
```

Bolt connects to `ws://127.0.0.1:18789/rpc` using `api_mode: ws_rpc`.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/openclaw-live --personal
./bolt-apps pack kit/examples/openclaw-live --personal --version 1.0.1 --out openclaw-live-1.0.1.boltpack
```
