# Live Apps and Agents (`runtime: live`)

> **Preview (coming in Bolt 0.1.186):** declarative `runtime: live` dashboards and ACP/SSE agent apps are in active development on dev builds and are not in a public Bolt release yet. Schema fields and behavior may change before release.

`runtime: live` connects Bolt directly to remote or loopback services over HTTP, SSE, WebSockets, or ACP without running any local shell command or script.

## 1. Choosing the right runtime

| What you are connecting | Recommended runtime / transport | Runs local scripts? | Secret storage |
| :--- | :--- | :--- | :--- |
| Text reshaping inside Bolt | `runtime: transform` | No | None needed |
| One-shot loopback REST query | `runtime: http_local` | No | Loopback only |
| Streaming chat, live dashboards, or remote HTTPS/WSS APIs | `runtime: live` | No | App-bound Vault grant via `vault_item_hint` |
| Custom local CLI automation | `runtime: bridge` | Yes | Local CLI login / keychain |
| Local or SSH interactive coding agent | Settings -> Agents (`stdio`, WS RPC, SSH, or OpenAI SSE) | Host process or remote endpoint | App-bound Vault grant |

See [the rules table](../kit/examples/QUICKSTART.md#4-the-rules-table) for row, action, timeout, and pane field limits enforced by Bolt.

## 2. `runtime: live` manifest shape

A minimal manifest places connection metadata under `live:` alongside `schema_version`, `runtime`, `id`, `chip`, `title`, `emits`, and `presentation`:

```yaml
schema_version: 2
runtime: live
id: nemoclaw-nim
chip: nemoclaw-nim
title: NemoClaw NIM
icon: Cpu
emits: Generic
live:
  transport: sse
  endpoint: https://integrate.api.nvidia.com/v1/chat/completions
  surface: chat
  api_mode: chat_completions
  model: nvidia/llama-3.3-nemotron-super-49b-v1
  vault_item_hint: nvidia-nim-api-key
  pii_floor: masked
  timeout_seconds: 30
  allowed_hosts: [integrate.api.nvidia.com]
presentation:
  widget: list
  title_field: name
```

### Supported `live:` fields

| Key | Required | Allowed values / notes |
| :--- | :--- | :--- |
| `transport` | Yes | `http`, `sse`, `ws`, `acp` |
| `endpoint` | Yes | `https://` or `wss://` for off-box hosts; `http://` or `ws://` for loopback only |
| `surface` | Yes | `card`, `chat`, `dashboard`, `channel` |
| `method` | No | `GET` or `POST` (used by `transport: http`, defaults to `GET`) |
| `api_mode` | No | chat completions (OpenAI-compatible), responses API, or JSON |
| `model` | No | Default model identifier sent for OpenAI-compatible streams |
| `parse` | No | `json`, `lines`, or `raw` (used by `transport: http`, defaults to `json`) |
| `rows_path` | No | Dotted path inside a JSON object response (for example `models`) |
| `headers` | No | Static headers or benign environment references; `Authorization` / `Cookie` / `Host` headers are refused |
| `session_header` | No | Optional session continuity header name (for example `x-hermes-session-id`) |
| `vault_item_hint` | No | Suggested Bolt Vault credential name linked silently at install/setup time |
| `timeout_seconds` | No | Whole seconds from 1 to 60 for request completion |
| `refresh_interval_secs` | No | Whole seconds from 5 to 3600 for live polling on `surface: dashboard` |
| `pii_floor` | No | `masked`, `strict`, or `unmasked` baseline boundary policy |
| `allowed_hosts` | No | Optional host allowlist verified against `endpoint` |
| `spec_digest` | No | Optional 64-character SHA-256 hex digest pin |

## 3. Trust boundaries (no local code execution)

- **Zero script execution:** `runtime: live` refuses `bridge`, `http`, and `detect` blocks at load time. Never ship scripts alongside a `runtime: live` pack.
- **Transport and SSRF checks:** Non-loopback endpoints require `https://` or `wss://`. Cloud metadata hosts, link-local ranges, unspecified addresses, embedded URL credentials, redirects off origin, and Bolt's reserved loopback ports (`13017-13027`, `15432-15441`) are refused both at validation time and at runtime.
- **No secrets in YAML or logs:** Static or environment-forwarded `Authorization`, `Cookie`, and `Host` headers are rejected. Remote API credentials stay in Bolt Vault (`vault_item_hint`) under app-bound grants and never enter prompt context.
- **Agent Gateway masking:** OpenAI-compatible agent traffic routed through Bolt's Agent Gateway masks secrets and PII before upstream egress and restores placeholders transparently in both buffered and streaming SSE responses.

## 4. Starter packs in `kit/examples/`

| Starter | Transport & surface | Target endpoint | Link |
| :--- | :--- | :--- | :--- |
| **Hermes Live** | `sse` / `chat` | Loopback Hermes OpenAI-compatible SSE demo or gateway | [`hermes-live`](../kit/examples/hermes-live) |
| **ACP Agent Live** | `acp` / `chat` | Loopback ACP WebSocket agent (`ws://127.0.0.1:18643/acp`) | [`acp-agent-live`](../kit/examples/acp-agent-live) |
| **OpenClaw Live** | `ws` / `chat` | Loopback OpenClaw JSON-RPC WebSocket (`18789`) | [`openclaw-live`](../kit/examples/openclaw-live) |
| **NemoClaw / NVIDIA NIM** | `sse` / `chat` | `https://integrate.api.nvidia.com/v1/chat/completions` + Vault grant + `pii_floor: masked` | [`nemoclaw-nim`](../kit/examples/nemoclaw-nim) |
| **Ollama Live Models** | `http` / `dashboard` | Loopback Ollama `GET /api/tags` polling every 15 s | [`ollama-live`](../kit/examples/ollama-live) |
| **Live Metrics HTTP** | `http` / `dashboard` | Loopback keep-alive telemetry `GET /api/metrics` polling every 5 s | [`live-metrics-http`](../kit/examples/live-metrics-http) |
| **Live Pulse WS** | `ws` / `dashboard` | Loopback keep-alive WebSocket pulse feed on `ws://127.0.0.1:18644/ws` | [`live-pulse-ws`](../kit/examples/live-pulse-ws) |

Copy any starter with:

```sh
./bolt-apps new hermes-live my-hermes-app --dir ~/my-apps
./bolt-apps lint ~/my-apps/my-hermes-app --personal
./bolt-apps ship ~/my-apps/my-hermes-app
```

## 5. Try the live starters locally in 30 seconds

Start the local demo endpoints (`hermes-live` SSE on port `18642`, `acp-agent-live` ACP WebSocket on port `18643`, and `live-metrics-http` + `live-pulse-ws` on port `18644`):

```sh
node demo-servers/start-all.mjs
```

In a second terminal, pack the starters you want to try:

```sh
./bolt-apps pack kit/examples/live-pulse-ws --personal
./bolt-apps pack kit/examples/live-metrics-http --personal
./bolt-apps pack kit/examples/hermes-live --personal
./bolt-apps pack kit/examples/acp-agent-live --personal
```

Drop the generated `.boltpack` files onto Bolt, confirm installation, and launch:

- `=live-pulse-ws` for the live WebSocket latency and throughput dashboard
- `=live-metrics-http` for the 5-second HTTP polling dashboard
- `/hermes-live` for streaming SSE agent chat (the live utilization gauge in the demo needs Bolt 0.1.182 or newer)
- `/acp-agent-live` for ACP WebSocket agent chat

See [`demo-servers/README.md`](../demo-servers/README.md) for endpoint routes, payload schemas, and standalone server commands.
