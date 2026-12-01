# hermes-live

Connects Bolt chat to a local Hermes OpenAI-compatible SSE server using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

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
