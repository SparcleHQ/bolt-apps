#!/usr/bin/env node
// Writes docs/widgets.md from schema/bolt-rules.json and kit/examples/capabilities.json.
// Run with --check to fail when the committed file is stale.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const rules = JSON.parse(fs.readFileSync(path.join(REPO, 'schema/bolt-rules.json'), 'utf8'));
const caps = JSON.parse(fs.readFileSync(path.join(REPO, 'kit/examples/capabilities.json'), 'utf8'));
const capById = new Map(caps.rows.map((r) => [r.id, r]));
const capByKind = new Map(caps.rows.filter((r) => r.kind).map((r) => [r.kind, r]));

const KIND_ORDER = [
	'cards',
	'chart',
	'table',
	'detail',
	'entity_preview',
	'markdown',
	'json_tree',
	'diff',
	'image_grid',
	'card',
	'heatmap',
	'gauge',
	'stack',
	'graph',
	'tabs',
];

const KIND_NOTES = {
	cards: 'Grid (`layout: grid`) or KPI tiles (`layout: tiles`). Tile `visual` modes (`ring`, `bullet`, `number`, `spark`, `strip`, `stack`, `visual_from`) added in `0.1.184`; text KPI tiles added in `0.1.185`.',
	chart: 'Types `line`, `bar`, `sparkline` in `0.1.181`; `pie`, `donut`, `area`, and multi-series `series` need `0.1.182`; `limit`, `marker`, `format`, `digits`, `locale`, and `from` added in `0.1.184`.',
	table: 'Sortable columns with totals (`sum`, `avg`, `min`, `max`, `count`). Column `bars`, `mark`, `activate`, `from`, `digits`, `locale`, and compact/bytes/duration `format` added in `0.1.184`.',
	detail: 'Selected-row key/value field list with optional copy button per field.',
	entity_preview: 'Selected-row preview with `tiles_above`, `fields`, `body`, `actions`, and 40 px `image_url`. Full-width `hero` inline image needs `0.1.182`.',
	markdown: 'Selected-row Markdown body with inline `data:image` support and footer `actions`.',
	json_tree: 'Selected-row collapsible JSON inspector reading a nested row field named in `source`.',
	diff: 'Selected-row line-by-line text comparison using `left`, `right`, `leftLabel`, and `rightLabel`.',
	image_grid: 'Square-cropped grid of inline `data:image` thumbnails (`1` to `8` columns); `from` row set added in `0.1.184`.',
	card: 'Compact single-card summary (`title`, `subtitle`, `actions`) for the selected row.',
	heatmap: 'Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). Grid or calendar heatmap (`x`, `y`, `value` or `rows`, `cols`); `from` row set added in `0.1.184`.',
	gauge: 'Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). Ring or half-circle gauge with `thresholds` for the selected row; `format`, `digits`, `locale` added in `0.1.184`.',
	stack: 'Needs Bolt `0.1.184` (`min_bolt_version: "0.1.184"`). Vertical stack of `cards`, `chart`, `table`, `heatmap` (`0.1.182`+), `gauge` (`0.1.182`+), `detail`, or `markdown` children (`from` row sets).',
	graph: 'Needs Bolt `0.1.184` (`min_bolt_version: "0.1.184"`). Node-and-edge service map (`id`, `label`, `status`, `to`, `group`).',
	tabs: 'Needs Bolt `0.1.185` (`min_bolt_version: "0.1.185"`). Multi-tab pane with `count_from` counts and `status` badges; each tab holds one widget or `stack`.',
};

const FEATURE_ROWS = [
	{
		label: '`chart` (`pie`, `donut`, `area`, `series`)',
		since: '0.1.182',
		example: 'kit/examples/chart-types',
		notes: 'Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). `pie` and `donut` take positive values; `series` plots multiple lines or areas.',
	},
	{
		label: '`entity_preview` `hero`',
		since: '0.1.182',
		example: 'kit/examples/hero-gallery',
		notes: 'Needs Bolt `0.1.182` (`min_bolt_version: "0.1.182"`). Full-width inline `data:image` banner above `tiles_above` and `title`.',
	},
	{
		label: '`stack` / `tabs` (`mode: selected_row`)',
		since: capById.get('widget.row_pane')?.since || '0.1.185',
		example: 'kit/examples/row-stack-gallery',
		notes: 'Needs Bolt `0.1.185` (`min_bolt_version: "0.1.185"`). Per-row `stack` or `tabs` using `where` row references (`{{row.field}}`) on `from` row sets.',
	},
];

const LIVE_TRANSPORTS = [
	{
		transport: 'http',
		since: '0.1.186 (preview)',
		example: 'kit/examples/live-metrics-http',
		also: 'kit/examples/ollama-live',
		notes: 'Declarative HTTP `GET`/`POST` polling (`refresh_interval_secs`) for `surface: dashboard` with zero local scripts.',
	},
	{
		transport: 'sse',
		since: '0.1.186 (preview)',
		example: 'kit/examples/hermes-live',
		also: 'kit/examples/nemoclaw-nim',
		notes: 'Streaming Server-Sent Events for `surface: chat`, supporting OpenAI-compatible streams, Vault grants, and in-chat widgets (`chart`, `table`, and `0.1.182`+ `gauge`).',
	},
	{
		transport: 'ws',
		since: '0.1.186 (preview)',
		example: 'kit/examples/live-pulse-ws',
		also: 'kit/examples/openclaw-live',
		notes: 'WebSocket streaming for real-time `surface: dashboard` telemetry or JSON-RPC `surface: chat`.',
	},
	{
		transport: 'acp',
		since: '0.1.186 (preview)',
		example: 'kit/examples/acp-agent-live',
		notes: 'Agent Client Protocol (ACP) over WebSocket for interactive `surface: chat` agents.',
	},
];

const cell = (s) => String(s).replace(/\|/g, '\\|').replace(/\n/g, ' ');
const exampleLink = (ex) => `[${path.basename(ex)}](../${ex})`;

export function render() {
	const appDataKinds = rules.widget_kinds.filter((k) => !rules.no_app_data_kinds.includes(k) && k !== 'map');
	const missing = appDataKinds.filter((k) => !KIND_ORDER.includes(k));
	if (missing.length) throw new Error(`build-widgets: missing app-data kinds in KIND_ORDER: ${missing.join(', ')}`);
	const extra = KIND_ORDER.filter((k) => !appDataKinds.includes(k));
	if (extra.length) throw new Error(`build-widgets: unknown kinds in KIND_ORDER: ${extra.join(', ')}`);

	const out = [
		'# Widgets and Live Transports Reference',
		'',
		'_Generated from `schema/bolt-rules.json` and `kit/examples/capabilities.json` by `scripts/build-widgets.mjs`: edit the generator or sources, not this file._',
		'',
		'Every app-data pane kind (`right_widget.kind`) and `runtime: live` transport supported by Bolt Apps, paired with its minimum Bolt version and a working example. For all numeric limits (rows, columns, footer buttons, timeouts, and field lengths), see [the rules table](../kit/examples/QUICKSTART.md#4-the-rules-table). For the full capability matrix, see [CAPABILITIES.md](../kit/examples/CAPABILITIES.md); for screenshots, see [Gallery](gallery.md).',
		'',
		'Note: `image`, `color`, `weather`, `date`, `calc`, and `map` are launcher-only built-ins and cannot display app data.',
		'',
		'## App-data widgets and `runtime: live` transports',
		'',
		'| Widget or feature | Since | Example | Notes |',
		'|---|---|---|---|',
	];

	for (const kind of KIND_ORDER) {
		const cap = capByKind.get(kind);
		if (!cap) throw new Error(`build-widgets: no capability row with kind=${kind}`);
		const since = rules.kind_since?.[kind] || cap.since || '0.1.181';
		const ex = cap.example ? exampleLink(cap.example) : 'none';
		out.push(`| \`${kind}\` | ${since} | ${ex} | ${cell(KIND_NOTES[kind])} |`);
	}

	for (const f of FEATURE_ROWS) {
		out.push(`| ${f.label} | ${f.since} | ${exampleLink(f.example)} | ${cell(f.notes)} |`);
	}

	for (const t of LIVE_TRANSPORTS) {
		const ex = t.also ? `${exampleLink(t.example)}, ${exampleLink(t.also)}` : exampleLink(t.example);
		out.push(`| \`runtime: live\` (\`transport: ${t.transport}\`) | ${t.since} | ${ex} | ${cell(t.notes)} |`);
	}

	out.push(
		'',
		'## Pick your Bolt version',
		'',
		'Set `min_bolt_version` in `bolt-app.json` to the oldest Bolt release that supports everything your app uses. See [Compatibility](COMPATIBILITY.md) for how older Bolt versions handle newer keys.',
		'',
		'- **0.1.181**: `cards` (`grid`, `tiles`), `chart` (`line`, `bar`, `sparkline`), `table`, `detail`, `entity_preview` (`tiles_above`, `image_url`), `markdown`, `json_tree`, `diff`, `image_grid`, `card`.',
		'- **0.1.182**: `heatmap` (`0.1.182`), `gauge` (`0.1.182`), `chart` types `pie`, `donut`, `area`, and multi-series `series` (`0.1.182`), plus `entity_preview` `hero` (`0.1.182`).',
		'- **0.1.184**: `stack`, `graph`, `cards` tile `visual` modes (`ring`, `bullet`, `number`, `spark`, `strip`, `stack`, `visual_from`, `target`, `limit`), `chart` `limit` and `marker`, `table` column `bars`, `mark`, and `activate`, `from` row sets, and `format` / `digits` / `locale`.',
		'- **0.1.185**: `tabs` (`count_from`, `status`), per-row `stack` and `tabs` (`mode: selected_row` with `where` row references), non-numeric text KPI tiles in `cards`, and install-time `min_bolt_version` enforcement.',
		'- **0.1.186 (preview)**: `runtime: live` apps with `http`, `sse`, `ws`, and `acp` transports (`surface`: `card`, `chat`, `dashboard`, `channel`) and zero local scripts. Preview feature in active development on dev builds, not in a public Bolt release yet; see [Live Apps and Agents](live-apps-and-agents.md).',
		'',
	);

	return out.join('\n').replace(/\n+$/, '\n');
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url))) {
	const f = path.join(REPO, 'docs/widgets.md');
	const text = render();
	if (process.argv.includes('--check')) {
		if (!fs.existsSync(f) || fs.readFileSync(f, 'utf8') !== text) {
			console.error('docs/widgets.md is stale: run node scripts/build-widgets.mjs');
			process.exit(1);
		}
	} else {
		fs.writeFileSync(f, text);
	}
}
