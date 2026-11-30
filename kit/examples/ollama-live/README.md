# ollama-live

Polls a local Ollama instance (`GET http://127.0.0.1:11434/api/tags`, JSON array path `models`) every `15` seconds into a live dashboard surface with no local script.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/ollama-live --personal
./bolt-apps pack kit/examples/ollama-live --personal --version 1.0.1 --out ollama-live-1.0.1.boltpack
```
