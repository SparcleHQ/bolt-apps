#!/usr/bin/env node
// Writes docs/gallery.md from docs/gallery.json and kit/examples/capabilities.json.
// Run with --check to fail when the committed file is stale.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const gallery = JSON.parse(fs.readFileSync(path.join(REPO, 'docs/gallery.json'), 'utf8'));
const caps = JSON.parse(fs.readFileSync(path.join(REPO, 'kit/examples/capabilities.json'), 'utf8'));
const capById = new Map(caps.rows.map((r) => [r.id, r]));

export const SECTIONS = [
	{
		category: 'live',
		heading: 'Live streaming and agent apps (0.1.186)',
		anchor: 'live-streaming-and-agent-apps-01186',
		intro: 'Declarative `runtime: live` apps streaming over WebSockets or SSE in Bolt `0.1.186` and newer (`min_bolt_version: "0.1.186"`).',
	},
	{
		category: 'dashboards',
		heading: 'Rich multi-tab dashboards (0.1.185)',
		anchor: 'rich-multi-tab-dashboards-01185',
		intro: 'Multi-tab and stacked dashboards combining KPI tiles, gauges (`0.1.182`+), heatmaps (`0.1.182`+), marked charts, and bar/tone tables.',
	},
	{
		category: 'interactive',
		heading: 'Interactive panes, drilling and forms',
		anchor: 'interactive-panes-drilling-and-forms',
		intro: 'Drill-down lists, per-row detail panes, footer actions, live lookup sources, and typed input forms.',
	},
	{
		category: 'workflow',
		heading: 'Install and authoring flow',
		anchor: 'install-and-authoring-flow',
		intro: 'End-to-end pack install review, first-run approval, and CLI authoring commands.',
	},
];

function escHtml(s) {
	return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function inlineCodeToHtml(s) {
	return escHtml(s).replace(/`([^`]+)`/g, '<code>$1</code>');
}

function renderEntryTable(e) {
	const imgs = (e.images || [])
		.map((i) => `<img src="images/${i.src}" alt="${escHtml(i.alt)}" width="480">`)
		.join('<br><br>');
	const capHtml = e.caps && e.caps.length
		? e.caps.map((id) => {
			const c = capById.get(id);
			if (!c) throw new Error(`build-gallery: unknown capability id "${id}" in entry ${e.id}`);
			return `<code>${escHtml(c.id)}</code> (${escHtml(c.since)})`;
		}).join(', ')
		: 'none';
	const details = [
		inlineCodeToHtml(e.caption),
		`<strong>Example:</strong> <a href="../kit/examples/${escHtml(e.example)}"><code>${escHtml(e.example)}</code></a>`,
		`<strong>Capability row:</strong> ${capHtml}`,
		`<strong>How to get this:</strong> ${inlineCodeToHtml(e.how)}`,
	].join('<br><br>');
	return [
		'<table width="100%">',
		'<tr><th width="480">Preview</th><th>Details</th></tr>',
		`<tr><td width="480" valign="top">${imgs}</td><td valign="top">${details}</td></tr>`,
		'</table>',
	];
}

export function render() {
	const videoPath = gallery.video.replace(/^https?:\/\//, '');
	const knownCats = new Set(SECTIONS.map((s) => s.category));
	for (const e of gallery.entries) {
		if (!knownCats.has(e.category)) {
			throw new Error(`build-gallery: entry ${e.id} has unknown category "${e.category}"`);
		}
	}

	const out = [
		'# See it in action',
		'',
		'_Generated from `docs/gallery.json` and `kit/examples/capabilities.json` by `scripts/build-gallery.mjs`: edit the JSON, not this file._',
		'',
		`> See [Anatomy of a Bolt App](anatomy.md) for the call-out key, [Widgets Reference](widgets.md) for every widget kind and Bolt version, and the 76 second video on the site: [${videoPath}](${gallery.video}).`,
		'',
		'Bolt screens for each example app. Most of the pictures are unedited captures of a real Bolt running the example on its own sample data; three are drawn by Bolt\'s own pane renderer from the same sample data, and each of those entries says so. Sample data is labelled in the pictures (SAMPLE chips or rows). Each entry names the example folder under `kit/examples/` and the row in [`kit/examples/capabilities.json`](../kit/examples/capabilities.json).',
		'',
		'## Contents',
		'',
	];

	for (let idx = 0; idx < SECTIONS.length; idx++) {
		const s = SECTIONS[idx];
		const count = gallery.entries.filter((e) => e.category === s.category).length;
		out.push(`${idx + 1}. [${s.heading}](#${s.anchor}) (${count})`);
	}

	for (const s of SECTIONS) {
		const entries = gallery.entries.filter((e) => e.category === s.category);
		out.push('', `## ${s.heading}`, '', s.intro);

		for (const e of entries) {
			out.push('', `### ${e.title}`, '', ...renderEntryTable(e));
		}
	}

	out.push(
		'',
		'## Live workspace and public-API examples',
		'',
		'These examples under `kit/examples/` connect to live local tools or free public APIs with built-in fixture fallbacks (screenshots will follow):',
		'',
		'| Example | Title | Right pane | Live source |',
		'|---|---|---|---|',
		'| [`fzf-find`](../kit/examples/fzf-find) | FZF File Finder | `markdown` + `emits: File` (Enter opens, Tab reveals in Finder) | Local `fzf --filter` workspace scan |',
		'| [`star-watch`](../kit/examples/star-watch) | Night Sky Watch | `entity_preview` + 440x220 PNG `hero` (0.1.182+) | Open-Meteo + Open-Meteo Geo + WhereTheISS |',
		'| [`flight-watch`](../kit/examples/flight-watch) | Live Flight Watch | `entity_preview` + 440x220 PNG `hero` (0.1.182+) | OpenSky Network + AviationWeather.gov + Open-Meteo |',
		'| [`diet-check`](../kit/examples/diet-check) | Diet & Nutrition Search | `entity_preview` | Open Food Facts |',
		'| [`recipe-hunt`](../kit/examples/recipe-hunt) | Recipe Finder | `entity_preview` | TheMealDB |',
		'| [`code-search`](../kit/examples/code-search) | OSS Code Search | `markdown` | `grep.app` + optional `GITHUB_TOKEN` |',
		'| [`pkg-radar`](../kit/examples/pkg-radar) | Package Registry Radar | `markdown` | npm, PyPI, crates.io + OSV.dev |',
		'| [`domain-intel`](../kit/examples/domain-intel) | Domain Recon | `detail` | Google DoH + RDAP + `crt.sh` |',
		'| [`edgar-fx`](../kit/examples/edgar-fx) | EDGAR & FX Brief | `json_tree` | SEC EDGAR XBRL + Frankfurter ECB FX |',
		'| [`med-lookup`](../kit/examples/med-lookup) | Med & Trials Lookup | `entity_preview` | openFDA + ClinicalTrials.gov |',
		'| [`mdn-docs`](../kit/examples/mdn-docs) | MDN Web Docs | `entity_preview` | MDN Web Docs |',
		'| [`hn-pulse`](../kit/examples/hn-pulse) | Hacker News Pulse | `entity_preview` | HN Algolia |',
		'| [`oss-radar`](../kit/examples/oss-radar) | Open Source Radar | `entity_preview` | GitHub Search API |',
		'| [`paper-radar`](../kit/examples/paper-radar) | Paper Radar | `entity_preview` | OpenAlex API |',
		'| [`reddit-pulse`](../kit/examples/reddit-pulse) | Community Threads | `markdown` | Lemmy API + optional `REDDIT_ACCESS_TOKEN` |',
		'| [`social-pulse`](../kit/examples/social-pulse) | Social Pulse | `markdown` | Bluesky API + optional `X_BEARER_TOKEN` |',
		'| [`account-intel`](../kit/examples/account-intel) | Account Intel | `entity_preview` | Google DoH + RDAP + HN Algolia |',
		'| [`talent-pulse`](../kit/examples/talent-pulse) | Talent & Author Pulse | `entity_preview` | GitHub Users + OpenAlex Authors |',
		'| [`geo-weather`](../kit/examples/geo-weather) | City Weather & Air Quality | `markdown` | Open-Meteo Forecast + Air Quality |',
		'| [`cloud-status`](../kit/examples/cloud-status) | Cloud Status Board | `tabs` (0.1.185+) + `graph` (0.1.184+) | 7 public Statuspage feeds |',
		'',
		'## Not shown yet',
		'',
		'JSON tree, branch explorer, repo-radar chart, the around example, and the 20 live workspace/public-API examples above have no clean Bolt capture yet.',
		'',
	);

	return out.join('\n').replace(/\n+$/, '\n');
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url))) {
	const f = path.join(REPO, 'docs/gallery.md');
	const text = render();
	if (process.argv.includes('--check')) {
		if (!fs.existsSync(f) || fs.readFileSync(f, 'utf8') !== text) {
			console.error('docs/gallery.md is stale: run node scripts/build-gallery.mjs');
			process.exit(1);
		}
	} else {
		fs.writeFileSync(f, text);
	}
}
