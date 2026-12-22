# Private Concierge

A flagship zero-script `runtime: live` starter pack for **Boltex by Sparcle** that connects a local-first AI concierge over OpenAI-compatible SSE (`http://127.0.0.1:18642/v1/chat/completions`) with mandatory PII masking (`pii_floor: masked`), Vault-backed credentials (`vault_item_hint: private-concierge-api-key`), and five bounded human-approval workflow actions.

No shell scripts, no background sidecars bundled in the pack, and no exposed browser debug ports.

## Sovereign Local Intelligence vs. Rented Cloud Autonomy

Most consumer and enterprise "personal AI agent" products rent you a cloud VM, ask for your passwords or session cookies, and run autonomously outside your device boundary. Private Concierge takes the opposite architecture:

| Dimension | Private Concierge on Boltex | Rented Cloud VM Agents |
| :--- | :--- | :--- |
| **Execution boundary** | Your local device (with optional self-hosted hardware) | Vendor-operated cloud VM |
| **Browser sessions** | Local logged-in browser automation with zero exposed CDP port | Remote headless browser with copied cookies or passwords |
| **Credentials & API keys** | Locked in Boltex Vault (`vault_item_hint`), never sent in prompts | Uploaded to third-party cloud storage |
| **PII & secret protection** | On-device masking enforced before egress (`pii_floor: masked`) | Raw messages and documents sent upstream |
| **Irreversible actions** | Paused at the risk boundary for 1-click human approval | Opaque background execution |
| **Model flexibility** | Local Ollama / Hermes or BYOK frontier models behind one firewall | Locked to vendor-chosen endpoints |

## What is included

- **Manifest:** `utilities/private-concierge.yaml` (`schema_version: 2`, `runtime: live`, `transport: sse`, `surface: chat`, `allowed_hosts: [127.0.0.1]`).
- **Privacy & credential guardrails:** `pii_floor: masked` keeps PII and secrets scrubbed before prompts leave the device; `vault_item_hint: private-concierge-api-key` binds any optional API token through Boltex Vault rather than plain YAML headers.
- **Five bounded approval actions** (each populates the composer for review and never executes an irreversible action automatically):
  - **Morning Brief** (`morning-brief`): synthesizes urgent updates, deadlines, and suggested follow-ups across connected feeds.
  - **Triage Unread** (`triage-unread`): sorts unread threads into Urgent, Needs Reply, Delegate, and Archive.
  - **Draft Reply** (`draft-reply`): writes a concise draft reply and pauses for edits before sending.
  - **Schedule Slot** (`schedule-slot`): proposes open calendar slots and prepares an invite summary without dispatching invites.
  - **Approve & Send** (`approve-send`): displays the exact recipient, subject, payload, or form fields and waits for explicit human confirmation before clicking Send, Submit, or Pay.

## Permissions

Declared in `bolt-app.json`:

- `network`: connects to the configured loopback endpoint (`127.0.0.1:18642`).
- `vault_grant`: references an optional app-bound Boltex Vault item (`private-concierge-api-key`) without embedding secrets in YAML.

No local command execution (`runs_commands`), no filesystem grants (`files`), and no bundled `scripts/` directory.

## Local-first setup

### 1. Choose your model backend

Private Concierge works with any OpenAI-compatible `/v1/chat/completions` SSE endpoint:

- **Demo SSE server (fastest smoke test):** start the repo's local server on port `18642`:
  ```sh
  node demo-servers/hermes-sse.mjs
  ```
- **Local Hermes gateway:** run Hermes on loopback port `18642`:
  ```sh
  # needs-network
  hermes gateway --host 127.0.0.1 --port 18642
  ```
- **Local Ollama (100% offline):** point `live.endpoint` to `http://127.0.0.1:11434/v1/chat/completions`, keep `live.allowed_hosts: ["127.0.0.1"]`, and set `live.model` to a local model you have pulled (for example `qwen2.5:14b` or `llama3.2`).
- **BYOK frontier models (cloud brain + local zero-trust firewall):** route to your own HTTPS OpenAI-compatible endpoint (or Boltex `/ai` BYOK Claude, OpenAI, Gemini, or Grok models) with the API key stored in Boltex Settings -> Vault under `private-concierge-api-key`. Update both `live.endpoint` (must use `https://`) and `live.allowed_hosts` to match the exact hostname. On-device PII masking remains active before prompts leave your machine.

### 2. Optional capabilities in Boltex

Pair this starter with Boltex's built-in local surfaces as needed:

- **`/channels`:** connect iMessage, WhatsApp, Signal, Telegram, or Discord feeds for unified morning briefings and reply triage.
- **Zero-CDP browser agent:** drive multi-step forms, bookings, and email replies inside your real logged-in browser without enabling a remote debugging port, pausing at Send, Submit, or Pay for a 1-click approval card.
- **Optional BYO Voice / SMS MCP:** attach your own Twilio or voice MCP server with credentials stored in Boltex Vault (no third-party cloud telecom middleman).

### 3. Lint, verify, and pack

Run from the repository root (`./bolt-apps keygen` once if you do not already have a signing key):

```sh
./bolt-apps lint apps/private-concierge --allow-tier3 --json
./bolt-apps verify apps/private-concierge --json
./bolt-apps pack apps/private-concierge --personal --version 1.0.0 --out private-concierge-1.0.0.boltpack
```

> **Note on `--allow-live` vs. `--allow-tier3`:** `--allow-live` is reserved for zero-script `runtime: live` apps pointing at a non-loopback `https://` or `wss://` endpoint. Because this local-first starter intentionally defaults to `http://127.0.0.1:18642` with `allowed_hosts: ["127.0.0.1"]`, use `--allow-tier3` (for reviewed gallery checks) or `--personal` (for self-signed local installs).

Drop the generated `.boltpack` onto Boltex Desktop, accept "Install an unverified Bolt pack?", then open Settings -> Desktop App -> User Apps to Review and accept its declared grants (`network` and `vault_grant`), and open `=private-concierge` or `/private-concierge`.
