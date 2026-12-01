# nemoclaw-nim

Connects Bolt chat to NVIDIA NIM / NemoClaw over HTTPS SSE without scripts, using an app-bound Vault credential (`nvidia-nim-api-key`) and masked PII egress.

See [`docs/live-apps-and-agents.md`](../../../docs/live-apps-and-agents.md) for field documentation and [the rules table](../QUICKSTART.md#4-the-rules-table) for limits.

## Endpoint and Vault setup

`nemoclaw-nim` connects to NVIDIA NIM over HTTPS SSE (`https://integrate.api.nvidia.com/v1/chat/completions`) using an app-bound Vault grant named `nvidia-nim-api-key`.

1. Store your NVIDIA API key (`nvapi-...`) in Bolt Settings -> Vault under the item name `nvidia-nim-api-key`.
2. Optional: verify your key reaches NVIDIA NIM from the terminal before opening `=nemoclaw-nim` in Bolt:

```sh
# needs-network
curl -N https://integrate.api.nvidia.com/v1/chat/completions \
  -H "Authorization: Bearer $NVIDIA_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"nvidia/llama-3.3-nemotron-super-49b-v1","stream":true,"messages":[{"role":"user","content":"ping"}]}'
```

To target a self-hosted local NIM container instead, run the NIM container on loopback (for example port `8000`) and update `live.endpoint` and `live.allowed_hosts` in `utilities/nemoclaw-nim.yaml` to `http://127.0.0.1:8000/v1/chat/completions` and `127.0.0.1`.

## Commands

Run `./bolt-apps keygen` once before packing.

```
./bolt-apps lint kit/examples/nemoclaw-nim --personal
./bolt-apps pack kit/examples/nemoclaw-nim --personal --version 1.0.1 --out nemoclaw-nim-1.0.1.boltpack
```
