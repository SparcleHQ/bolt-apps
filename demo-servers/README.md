# Bolt Demo Servers

Zero-dependency local Node servers (Node 18+) for trying the `runtime: live` starter packs on `127.0.0.1`.

| Server | Default endpoint | Starter packs |
| :--- | :--- | :--- |
| `demo-servers/live-pulse-ws.mjs` | `ws://127.0.0.1:18644/ws`, `http://127.0.0.1:18644/api/metrics` | `live-pulse-ws`, `live-metrics-http` |
| `demo-servers/hermes-sse.mjs` | `http://127.0.0.1:18642/v1/chat/completions` | `hermes-live` |
| `demo-servers/acp-agent.mjs` | `ws://127.0.0.1:18643/acp` | `acp-agent-live` |

See [`docs/live-apps-and-agents.md`](../docs/live-apps-and-agents.md) for manifest fields and [the rules table](../kit/examples/QUICKSTART.md#4-the-rules-table) for limits.

## 30-second tryout

Start all three servers together:

```sh
node demo-servers/start-all.mjs
```

Or start a single server (each supports `--port <n>` and `PORT`):

```sh
node demo-servers/live-pulse-ws.mjs
node demo-servers/hermes-sse.mjs
node demo-servers/acp-agent.mjs
```

## Pack and install with `bolt-apps`

Run `./bolt-apps keygen` once, then lint and pack any starter with `--personal`:

```sh
./bolt-apps keygen
./bolt-apps pack kit/examples/live-pulse-ws --personal --out live-pulse-ws.boltpack
./bolt-apps pack kit/examples/live-metrics-http --personal --out live-metrics-http.boltpack
./bolt-apps pack kit/examples/hermes-live --personal --out hermes-live.boltpack
./bolt-apps pack kit/examples/acp-agent-live --personal --out acp-agent-live.boltpack
```

Install the `.boltpack` in Bolt and open `=live-pulse-ws`, `=live-metrics-http`, `/hermes-live`, or `/acp-agent-live`.

## Quick endpoint checks

```sh
curl -s http://127.0.0.1:18644/health
curl -s http://127.0.0.1:18644/api/metrics
curl -s http://127.0.0.1:18642/v1/models
curl -N http://127.0.0.1:18642/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H 'x-hermes-session-id: demo-session' \
  -d '{"model":"hermes-3-demo","stream":true,"messages":[{"role":"user","content":"status"}]}'
```
