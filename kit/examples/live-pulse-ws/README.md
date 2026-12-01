# live-pulse-ws

Connects to a local keep-alive WebSocket feed (`ws://127.0.0.1:18644/ws`) on a live dashboard surface using declarative `runtime: live` configuration with no scripts.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Try it end to end locally

1. **Start the demo server** (listens on `127.0.0.1:18644` for both WebSocket and HTTP telemetry; or run `node demo-servers/start-all.mjs` to start all three demo servers together):

   ```sh
   node demo-servers/live-pulse-ws.mjs
   ```

2. **Pack and install** (run `./bolt-apps keygen` once if you do not have a key yet), then drop the generated `.boltpack` into Bolt (`0.1.186` preview):

   ```sh
   ./bolt-apps lint kit/examples/live-pulse-ws --personal
   ./bolt-apps pack kit/examples/live-pulse-ws --personal
   ```

3. **Launch the chip:** open the Bolt launcher and run `=live-pulse-ws`.

## Local endpoint setup

Start a local WebSocket server on `ws://127.0.0.1:18644/ws` emitting JSON telemetry snapshots (arrays or objects with `name`, `status`, `latency_ms`, `rps`, `queue_depth`, and `tick`) before opening `=live-pulse-ws` in Bolt:

```sh
# needs-network
python3 -c '
import asyncio, json, time, websockets
async def handler(ws):
    while True:
        t = int(time.time())
        await ws.send(json.dumps([
            {"name": "api-gw", "status": "ok", "latency_ms": 18 + (t % 9), "rps": 420 + (t % 30), "queue_depth": 2, "tick": t},
            {"name": "auth-svc", "status": "ok", "latency_ms": 11 + (t % 5), "rps": 210 + (t % 15), "queue_depth": 0, "tick": t}
        ]))
        await asyncio.sleep(2)
async def main():
    async with websockets.serve(handler, "127.0.0.1", 18644):
        await asyncio.Future()
asyncio.run(main())
'
```

(Requires the `websockets` Python package: `pip install websockets`.)

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/live-pulse-ws --personal
./bolt-apps pack kit/examples/live-pulse-ws --personal --version 1.0.1 --out live-pulse-ws-1.0.1.boltpack
```
