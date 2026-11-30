# nemoclaw-nim

Connects Bolt chat to NVIDIA NIM / NemoClaw over HTTPS SSE without scripts, using an app-bound Vault credential (`nvidia-nim-api-key`) and masked PII egress.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/nemoclaw-nim --personal
./bolt-apps pack kit/examples/nemoclaw-nim --personal --version 1.0.1 --out nemoclaw-nim-1.0.1.boltpack
```
