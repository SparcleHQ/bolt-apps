# Widgets and Live Transports Reference

_Generated from `schema/bolt-rules.json` and `kit/examples/capabilities.json` by `scripts/build-widgets.mjs`: edit the generator or sources, not this file._

Every app-data pane kind (`right_widget.kind`) and `runtime: live` transport supported by Bolt Apps, paired with its minimum Bolt version and a working example. For all numeric limits (rows, columns, footer buttons, timeouts, and field lengths), see [the rules table](../kit/examples/QUICKSTART.md#4-the-rules-table). For the full capability matrix, see [CAPABILITIES.md](../kit/examples/CAPABILITIES.md); for screenshots, see [Gallery](gallery.md).

Note: `image`, `color`, `weather`, `date`, `calc`, and `map` are launcher-only built-ins and cannot display app data.

## App-data widgets and `runtime: live` transports

| Widget or feature | Since | Example | Notes |
|---|---|---|---|
| `cards` | 0.1.181 | [acme-dash](../kit/examples/acme-dash) | Grid (`layout: grid`) or KPI tiles (`layout: tiles`). Tile `visual` modes (`ring`, `bullet`, `number`, `spark`, `strip`, `stack`, `visual_from`) added in `0.1.184`; text KPI tiles added in `0.1.185`. |
| `chart` | 0.1.181 | [widget-gallery](../kit/examples/widget-gallery) | Types `line`, `bar`, `sparkline` in `0.1.181`; `pie`, `donut`, `area`, and multi-series `series` need `0.1.182`; `limit`, `marker`, `format`, `digits`, `locale`, and `from` added in `0.1.184`. |
| `table` | 0.1.181 | [widget-gallery](../kit/examples/widget-gallery) | Sortable columns with totals (`sum`, `avg`, `min`, `max`, `count`). Column `bars`, `mark`, `activate`, `from`, `digits`, `locale`, and compact/bytes/duration `format` added in `0.1.184`. |
| `detail` | 0.1.181 | [widget-gallery](../kit/examples/widget-gallery) | Selected-row key/value field list with optional copy button per field. |
| `entity_preview` | 0.1.181 | [portal-template](../kit/examples/portal-template) | Selected-row preview with `tiles_above`, `fields`, `body`, `actions`, and 40 px `image_url`. Full-width `hero` inline image needs `0.1.182`. |
| `markdown` | 0.1.181 | [widget-gallery](../kit/examples/widget-gallery) | Selected-row Markdown body with inline `data:image` support and footer `actions`. |
| `json_tree` | 0.1.181 | [widget-gallery](../kit/examples/widget-gallery) | Selected-row collapsible JSON inspector reading a nested row field named in `source`. |
| `diff` | 0.1.181 | [widget-gallery](../kit/examples/widget-gallery) | Selected-row line-by-line text comparison using `left`, `right`, `leftLabel`, and `rightLabel`. |
| `image_grid` | 0.1.181 | [widget-gallery-2](../kit/examples/widget-gallery-2) | Square-cropped grid of inline `data:image` thumbnails (`1` to `8` columns); `from` row set added in `0.1.184`. |
| `card` | 0.1.181 | [widget-gallery-2](../kit/examples/widget-gallery-2) | Compact single-card summary (`title`, `subtitle`, `actions`) for the selected row. |
| `heatmap` | 0.1.182 | [chart-types](../kit/examples/chart-types) | Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). Grid or calendar heatmap (`x`, `y`, `value` or `rows`, `cols`); `from` row set added in `0.1.184`. |
| `gauge` | 0.1.182 | [chart-types](../kit/examples/chart-types) | Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). Ring or half-circle gauge with `thresholds` for the selected row; `format`, `digits`, `locale` added in `0.1.184`. |
| `stack` | 0.1.184 | [chart-types](../kit/examples/chart-types) | Needs Bolt `0.1.184` (`min_bolt_version: "0.1.184"`). Vertical stack of `cards`, `chart`, `table`, `heatmap` (`0.1.182`+), `gauge` (`0.1.182`+), `detail`, or `markdown` children (`from` row sets). |
| `graph` | 0.1.184 | [widget-gallery-2](../kit/examples/widget-gallery-2) | Needs Bolt `0.1.184` (`min_bolt_version: "0.1.184"`). Node-and-edge service map (`id`, `label`, `status`, `to`, `group`). |
| `tabs` | 0.1.185 | [tabs-gallery](../kit/examples/tabs-gallery) | Needs Bolt `0.1.185` (`min_bolt_version: "0.1.185"`). Multi-tab pane with `count_from` counts and `status` badges; each tab holds one widget or `stack`. |
| `chart` (`pie`, `donut`, `area`, `series`) | 0.1.182 | [chart-types](../kit/examples/chart-types) | Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). `pie` and `donut` take positive values; `series` plots multiple lines or areas. |
| `entity_preview` `hero` | 0.1.182 | [hero-gallery](../kit/examples/hero-gallery) | Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). Full-width inline `data:image` banner above `tiles_above` and `title`. |
| `stack` / `tabs` (`mode: selected_row`) | 0.1.185 | [row-stack-gallery](../kit/examples/row-stack-gallery) | Needs Bolt `0.1.185` (`min_bolt_version: "0.1.185"`). Per-row `stack` or `tabs` using `where` row references (`{{row.field}}`) on `from` row sets. |
| `runtime: live` (`transport: http`) | 0.1.186 (preview) | [live-metrics-http](../kit/examples/live-metrics-http), [ollama-live](../kit/examples/ollama-live) | Declarative HTTP `GET`/`POST` polling (`refresh_interval_secs`) for `surface: dashboard` with zero local scripts. |
| `runtime: live` (`transport: sse`) | 0.1.186 (preview) | [hermes-live](../kit/examples/hermes-live), [nemoclaw-nim](../kit/examples/nemoclaw-nim) | Streaming Server-Sent Events for `surface: chat`, supporting OpenAI-compatible streams, Vault grants, and in-chat widgets (`chart`, `table`, and `0.1.182`+ `gauge`). |
| `runtime: live` (`transport: ws`) | 0.1.186 (preview) | [live-pulse-ws](../kit/examples/live-pulse-ws), [openclaw-live](../kit/examples/openclaw-live) | WebSocket streaming for real-time `surface: dashboard` telemetry or JSON-RPC `surface: chat`. |
| `runtime: live` (`transport: acp`) | 0.1.186 (preview) | [acp-agent-live](../kit/examples/acp-agent-live) | Agent Client Protocol (ACP) over WebSocket for interactive `surface: chat` agents. |

## Pick your Bolt version

Set `min_bolt_version` in `bolt-app.json` to the oldest Bolt release that supports everything your app uses. See [Compatibility](COMPATIBILITY.md) for how older Bolt versions handle newer keys.

- **0.1.181**: `cards` (`grid`, `tiles`), `chart` (`line`, `bar`, `sparkline`), `table`, `detail`, `entity_preview` (`tiles_above`, `image_url`), `markdown`, `json_tree`, `diff`, `image_grid`, `card`.
- **0.1.182**: `heatmap` (`0.1.182`), `gauge` (`0.1.182`), `chart` types `pie`, `donut`, `area`, and multi-series `series` (`0.1.182`), plus `entity_preview` `hero` (`0.1.182`).
- **0.1.184**: `stack`, `graph`, `cards` tile `visual` modes (`ring`, `bullet`, `number`, `spark`, `strip`, `stack`, `visual_from`, `target`, `limit`), `chart` `limit` and `marker`, `table` column `bars`, `mark`, and `activate`, `from` row sets, and `format` / `digits` / `locale`.
- **0.1.185**: `tabs` (`count_from`, `status`), per-row `stack` and `tabs` (`mode: selected_row` with `where` row references), non-numeric text KPI tiles in `cards`, and install-time `min_bolt_version` enforcement.
- **0.1.186 (preview)**: `runtime: live` apps with `http`, `sse`, `ws`, and `acp` transports (`surface`: `card`, `chat`, `dashboard`, `channel`) and zero local scripts. Preview feature in active development on dev builds, not in a public Bolt release yet; see [Live Apps and Agents](live-apps-and-agents.md).
