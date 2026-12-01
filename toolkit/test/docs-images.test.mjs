// Run: node --test toolkit/test/docs-images.test.mjs
// The picture docs: every image exists and is small, has alt text, the anatomy snippets are real lines of the example files,
// and every example id and capability row they name exists.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const read = (f) => fs.readFileSync(path.join(REPO, f), 'utf8');
const exists = (f) => fs.existsSync(path.join(REPO, f));
const DOC_FILES = ['README.md', 'docs/anatomy.md', 'docs/gallery.md', 'docs/roadmap.md'];
const NEW_DOCS = ['docs/anatomy.md', 'docs/gallery.md', 'docs/gallery.json'];
const IMG_DIR = path.join(REPO, 'docs/images');
const CAPS = new Set(JSON.parse(read('kit/examples/capabilities.json')).rows.map((r) => r.id));

// ![alt](target) and <img src="target" alt="alt" width="..."> with a local target
function imageRefs(file) {
	const text = read(file);
	const out = [];
	for (const m of text.matchAll(/!\[([^\]]*)\]\(([^)\s]+)\)/g)) {
		if (!/^https?:/.test(m[2])) out.push({ file, alt: m[1], target: m[2] });
	}
	for (const m of text.matchAll(/<img\b[^>]*>/gi)) {
		const tag = m[0];
		const src = /\bsrc=["']([^"']+)["']/i.exec(tag)?.[1];
		const alt = /\balt=["']([^"']*)["']/i.exec(tag)?.[1] ?? '';
		if (src && !/^https?:/.test(src)) out.push({ file, alt, target: src });
	}
	return out;
}

test('every image referenced in README and docs exists and has alt text', () => {
	let n = 0;
	for (const f of DOC_FILES) for (const r of imageRefs(f)) {
		n++;
		const abs = path.normalize(path.join(path.dirname(f), r.target));
		assert.ok(exists(abs), `${f}: missing ${r.target}`);
		assert.ok(r.alt.trim().length >= 20, `${f}: alt text too short for ${r.target}`);
	}
	assert.ok(n >= 25, `expected the pictures to be referenced, found ${n}`);
});

test('every file in docs/images is used by a doc, and sizes are capped', () => {
	const used = new Set(DOC_FILES.flatMap((f) => imageRefs(f).map((r) => path.basename(r.target))));
	let total = 0;
	for (const name of fs.readdirSync(IMG_DIR)) {
		const size = fs.statSync(path.join(IMG_DIR, name)).size;
		total += size;
		assert.ok(size < 1.5 * 1024 * 1024, `${name} is ${size} bytes (cap 1.5 MB)`);
		assert.ok(used.has(name), `${name} is not referenced by any doc`);
		assert.ok(!/\.(mp4|mov|webm)$/i.test(name), `${name}: no video files in the repo`);
		assert.match(name, /^[a-z0-9]+(-[a-z0-9]+)+\.(png|gif)$/, `${name}: name must be <app>-<what>.png or .gif`);
	}
	assert.ok(total < 6 * 1024 * 1024, `docs/images is ${total} bytes (cap 6 MB)`);
});

test('the new docs have no em dash or en dash and no non-ASCII', () => {
	for (const f of NEW_DOCS) assert.ok(!/[^\x00-\x7f]/.test(read(f)), `${f} has a non-ASCII character`);
	assert.ok(!/[\u2013\u2014]/.test(read('README.md')), 'README.md has a dash character');
});

test('gallery.md equals what gallery.json says, and every entry is real', () => {
	const g = JSON.parse(read('docs/gallery.json')), md = read('docs/gallery.md');
	assert.ok(g.entries.length >= 10);
	assert.equal(g.anatomy.length, 4);
	for (const a of g.anatomy) { assert.ok(exists(`docs/images/${a.src}`), `anatomy image ${a.src}`); assert.ok(a.alt.length >= 20 && a.title, `anatomy ${a.src}`); assert.ok(read('docs/anatomy.md').includes(`![${a.alt}](images/${a.src})`)); }
	for (const e of g.entries) {
		assert.ok(exists(`kit/examples/${e.example}`), `example ${e.example}`);
		assert.ok(e.caption && e.how, `${e.id}: caption and how`);
		for (const c of e.caps) assert.ok(CAPS.has(c), `capability row ${c}`);
		for (const i of e.images) {
			assert.ok(exists(`docs/images/${i.src}`), `image ${i.src}`);
			assert.ok(i.alt.length >= 20, `alt for ${i.src}`);
			const esc = i.alt.replace(/&/g, '&amp;').replace(/"/g, '&quot;');
			assert.ok(
				md.includes(`![${i.alt}](images/${i.src})`) || md.includes(`src="images/${i.src}" alt="${esc}"`),
				`gallery.md lacks ${i.src}`,
			);
		}
	}
});

test('anatomy.md: quoted lines are real lines of the named example file, and every example id and capability row exists', () => {
	const md = read('docs/anatomy.md');
	const blocks = [...md.matchAll(/Source: `([^`]+)`\n\n```yaml\n([\s\S]*?)```/g)];
	assert.equal(blocks.length, 4, 'four snippets');
	for (const [, file, body] of blocks) {
		assert.ok(exists(file), `${file} exists`);
		const lines = new Set(read(file).split('\n').map((l) => l.trim()));
		for (const line of body.split('\n').filter((l) => l.trim() && !l.trim().startsWith('#'))) {
			assert.ok(lines.has(line.trim()), `${file} has no line: ${line.trim()}`);
			const key = line.trim().replace(/^- /, '').match(/^\{?\s*([a-z_]+):/);
			if (key) assert.ok(read(file).includes(`${key[1]}:`), `${file}: key ${key[1]}`);
		}
	}
	for (const [, id] of md.matchAll(/kit\/examples\/([a-z][a-z0-9-]+)(?=[`)/])/g)) assert.ok(exists(`kit/examples/${id}`), `example ${id}`);
	const capCells = [...md.matchAll(/^\|.*\| ((?:`[a-z_]+\.[a-z_]+`(?:, )?)+) \|$/gm)].flatMap((m) => [...m[1].matchAll(/`([^`]+)`/g)].map((x) => x[1]));
	assert.ok(capCells.length >= 15);
	for (const c of capCells) assert.ok(CAPS.has(c), `capability row ${c}`);
});

test('anatomy.md: dotted keys named in the tables exist in the example file or the schema', () => {
	const md = read('docs/anatomy.md');
	const haystack = read('schema/bolt-app.schema.json') + read('schema/bolt-rules.json') + read('kit/examples/acme-dash/utilities/acme-dash.yaml')
		+ read('kit/examples/pulse-feed/utilities/pulse-feed.yaml') + read('kit/examples/unit-convert/utilities/unit-convert.yaml');
	for (const [, cell] of md.matchAll(/^\| \d \|[^|]*\| ([^|]*) \|[^|]*\|$/gm))
		for (const [, tok] of cell.matchAll(/`([a-z_][a-z_.]*)(?::[^`]*)?`/g))
			for (const part of tok.split('.')) assert.ok(haystack.includes(part), `key ${part} (from ${tok}) not found in the example files or schemas`);
});

function imageDimensions(buf, fileName) {
	if (fileName.endsWith('.png')) {
		assert.equal(buf.subarray(0, 8).toString('hex'), '89504e470d0a1a0a', `${fileName}: invalid PNG signature`);
		assert.equal(buf.toString('ascii', 12, 16), 'IHDR', `${fileName}: missing IHDR chunk`);
		return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
	}
	if (fileName.endsWith('.gif')) {
		const hdr = buf.toString('ascii', 0, 6);
		assert.ok(hdr === 'GIF87a' || hdr === 'GIF89a', `${fileName}: invalid GIF header`);
		return { w: buf.readUInt16LE(6), h: buf.readUInt16LE(8) };
	}
	assert.fail(`${fileName}: unsupported image format for dimension check`);
}

test('gallery.json image dimensions match the PNG IHDR and GIF headers on disk', () => {
	const g = JSON.parse(read('docs/gallery.json'));
	const images = [...g.entries.flatMap((e) => e.images), ...g.anatomy];
	let checked = 0;
	for (const i of images) {
		if (i.w === undefined && i.h === undefined) continue;
		assert.ok(Number.isInteger(i.w) && Number.isInteger(i.h), `${i.src}: both w and h must be integers`);
		const actual = imageDimensions(fs.readFileSync(path.join(IMG_DIR, i.src)), i.src);
		assert.equal(i.w, actual.w, `${i.src}: width ${i.w} does not match disk ${actual.w}`);
		assert.equal(i.h, actual.h, `${i.src}: height ${i.h} does not match disk ${actual.h}`);
		checked++;
	}
	assert.ok(checked >= 15, `expected at least 15 dimensioned gallery entries, checked ${checked}`);
});

test('every HTML img tag in README, gallery, and roadmap specifies a numeric width', () => {
	let count = 0;
	for (const f of ['README.md', 'docs/gallery.md', 'docs/roadmap.md']) {
		for (const m of read(f).matchAll(/<img\b[^>]*>/gi)) {
			count++;
			assert.match(m[0], /\bwidth=["']\d+["']/i, `${f}: img tag lacks numeric width attribute: ${m[0]}`);
		}
	}
	assert.ok(count >= 40, `expected uniform HTML img tags across docs, found ${count}`);
});
