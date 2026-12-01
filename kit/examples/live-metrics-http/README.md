# live-metrics-http

Polls a local telemetry server (`GET http://127.0.0.1:18644/api/metrics`, JSON array path `services`) every `5` seconds into a live dashboard surface with no local script.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Try it end to end locally

1. **Start the demo server** (listens on `127.0.0.1:18644` and serves `GET /api/metrics` alongside the WebSocket feed; or run `node demo-servers/start-all.mjs` to start all three demo servers together):

   ```sh
   node demo-servers/live-pulse-ws.mjs
   ```

2. **Pack and install** (run `./bolt-apps keygen` once if you do not have a key yet), then drop the generated `.boltpack` into Bolt (`0.1.186` preview):

   ```sh
   ./bolt-apps lint kit/examples/live-metrics-http --personal
   ./bolt-apps pack kit/examples/live-metrics-http --personal
   ```

3. **Launch the chip:** open the Bolt launcher and run `=live-metrics-http`.

## Local endpoint setup

Start a local HTTP telemetry server on `127.0.0.1:18644` serving `GET /api/metrics` with a JSON object containing a `services` array before opening `=live-metrics-http` in Bolt:

```sh
# needs-network
python3 -c '
import json, time
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/api/metrics":
            self.send_response(404); self.end_headers(); return
        t = int(time.time())
        body = json.dumps({"services": [
            {"id": "api", "name": "api-gw", "status": "ok", "latency_ms": 18 + (t % 9), "rps": 420 + (t % 30), "queue_depth": 2, "tick": t},
            {"id": "auth", "name": "auth-svc", "status": "ok", "latency_ms": 11 + (t % 5), "rps": 210 + (t % 15), "queue_depth": 0, "tick": t}
        ]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
HTTPServer(("127.0.0.1", 18644), H).serve_forever()
'
```

Verify the endpoint with `curl -s http://127.0.0.1:18644/api/metrics`.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/live-metrics-http --personal
./bolt-apps pack kit/examples/live-metrics-http --personal --version 1.0.1 --out live-metrics-http-1.0.1.boltpack
```
