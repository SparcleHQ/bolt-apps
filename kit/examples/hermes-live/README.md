# hermes-live

Connects Bolt chat to a local Hermes OpenAI-compatible SSE server using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Try it end to end locally

1. **Start the demo server** (listens on `127.0.0.1:18642` for OpenAI-compatible SSE chat; or run `node demo-servers/start-all.mjs` to start all three demo servers together):

   ```sh
   node demo-servers/hermes-sse.mjs
   ```

2. **Pack and install** (run `./bolt-apps keygen` once if you do not have a key yet), then drop the generated `.boltpack` into Bolt (`0.1.186` preview):

   ```sh
   ./bolt-apps lint kit/examples/hermes-live --personal
   ./bolt-apps pack kit/examples/hermes-live --personal
   ```

3. **Launch the chip:** open Bolt chat and run `/hermes-live`.

## Local endpoint setup

Start a local Hermes OpenAI-compatible SSE server listening on `127.0.0.1:18642` before opening `=hermes-live` in Bolt:

```sh
# needs-network
hermes gateway --host 127.0.0.1 --port 18642
```

Verify the SSE endpoint responds on `/v1/chat/completions`:

```sh
# needs-network
curl -N http://127.0.0.1:18642/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H 'x-hermes-session-id: test-session' \
  -d '{"model":"hermes-3-demo","stream":true,"messages":[{"role":"user","content":"ping"}]}'
```

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/hermes-live --personal
./bolt-apps pack kit/examples/hermes-live --personal --version 1.0.1 --out hermes-live-1.0.1.boltpack
```
