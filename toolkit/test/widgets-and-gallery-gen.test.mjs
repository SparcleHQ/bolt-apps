// Run: node --test toolkit/test/widgets-and-gallery-gen.test.mjs
// Checks that docs/widgets.md and docs/gallery.md are fresh, cover all widget kinds and gallery categories,
// obey pure ASCII and no-dash rules, and qualify 0.1.182 chart/widget types on every line that names them.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const read = (f) => fs.readFileSync(path.join(REPO, f), 'utf8');

const VALID_CATEGORIES = ['live', 'dashboards', 'interactive', 'workflow'];
const SECTION_HEADINGS = [
	'## Live streaming and agent apps (0.1.186 preview)',
	'## Rich multi-tab dashboards (0.1.185)',
	'## Interactive panes, drilling and forms',
	'## Install and authoring flow',
];

test('scripts/build-widgets.mjs --check exits 0', () => {
	const r = spawnSync(process.execPath, [path.join(REPO, 'scripts/build-widgets.mjs'), '--check'], {
		cwd: REPO,
		encoding: 'utf8',
	});
	assert.equal(r.status, 0, r.stderr || r.stdout);
});

test('scripts/build-gallery.mjs --check exits 0', () => {
	const r = spawnSync(process.execPath, [path.join(REPO, 'scripts/build-gallery.mjs'), '--check'], {
		cwd: REPO,
		encoding: 'utf8',
	});
	assert.equal(r.status, 0, r.stderr || r.stdout);
});

test('docs/widgets.md covers all app-data widget kinds, live transports, and version summary', () => {
	const rules = JSON.parse(read('schema/bolt-rules.json'));
	const appDataKinds = rules.widget_kinds.filter((k) => !rules.no_app_data_kinds.includes(k) && k !== 'map');
	const md = read('docs/widgets.md');

	for (const k of appDataKinds) {
		assert.ok(md.includes(`| \`${k}\` |`), `docs/widgets.md missing widget row for ${k}`);
	}
	for (const transport of ['http', 'sse', 'ws', 'acp']) {
		assert.ok(md.includes(`\`transport: ${transport}\``), `docs/widgets.md missing live transport ${transport}`);
	}
	assert.match(md, /## Pick your Bolt version/);
	for (const ver of ['**0.1.181**', '**0.1.182**', '**0.1.184**', '**0.1.185**', '**0.1.186 (preview)**']) {
		assert.ok(md.includes(ver), `docs/widgets.md missing version summary ${ver}`);
	}
});

test('docs/gallery.json and docs/gallery.md cover all four categories and use side-by-side tables for multi-image entries', () => {
	const gallery = JSON.parse(read('docs/gallery.json'));
	const md = read('docs/gallery.md');

	const seen = new Set();
	const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;');
	for (const e of gallery.entries) {
		assert.ok(VALID_CATEGORIES.includes(e.category), `${e.id} has invalid category ${e.category}`);
		seen.add(e.category);
		if (e.images.length >= 2) {
			const cellPct = e.images.length === 2 ? '50%' : '33%';
			const imgWidth = e.images.length === 2 ? 440 : 290;
			const expectedCells = e.images.map((i) => `<td width="${cellPct}" valign="top"><img src="images/${i.src}" alt="${esc(i.alt)}" width="${imgWidth}"></td>`).join('');
			assert.ok(md.includes(`<table width="100%"><tr>${expectedCells}</tr></table>`), `${e.id}: expected side-by-side HTML table row in docs/gallery.md`);
		} else if (e.images.length === 1) {
			const i = e.images[0];
			assert.ok(md.includes(`<img src="images/${i.src}" alt="${esc(i.alt)}" width="720">`), `${e.id}: expected uniform width="720" img tag in docs/gallery.md`);
		}
	}
	assert.deepEqual([...seen].sort(), [...VALID_CATEGORIES].sort());
	for (const heading of SECTION_HEADINGS) {
		assert.ok(md.includes(heading), `docs/gallery.md missing heading: ${heading}`);
	}
});

test('generated docs have pure ASCII, zero em/en dashes, and proper 0.1.182 qualification', () => {
	for (const f of ['docs/widgets.md', 'docs/gallery.md', 'docs/gallery.json']) {
		const text = read(f);
		assert.ok(!/[\u2013\u2014]/.test(text), `${f} contains an em dash or en dash`);
		assert.ok(!/[^\x00-\x7f]/.test(text), `${f} contains non-ASCII characters`);
	}
	for (const f of ['docs/widgets.md', 'docs/gallery.md']) {
		read(f).split('\n').forEach((line, idx) => {
			if (/\b(pie|donut|heatmap|gauge)\b/i.test(line)) {
				assert.match(line, /\b(not|cannot|never|182)\b/i, `${f}:${idx + 1} names chart/widget without 182/not/cannot/never`);
			}
		});
	}
});
