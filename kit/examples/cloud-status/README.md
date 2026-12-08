# Cloud Status

Polls seven live Atlassian Statuspage feeds in parallel (GitHub, Cloudflare, OpenAI, Datadog, Vercel, Linear, Atlassian). Needs Bolt 182 and newer (`0.1.185` for tabs, gauge, and graph).

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/cloud-status --personal
./bolt-apps check kit/examples/cloud-status
./bolt-apps pack kit/examples/cloud-status --personal --version 1.2.0 --out ../cloud-status-1.2.0.boltpack
./bolt-apps verify ../cloud-status-1.2.0.boltpack
```
