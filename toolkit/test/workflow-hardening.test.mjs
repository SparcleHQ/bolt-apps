// Run: node --test toolkit/test/workflow-hardening.test.mjs
// Verifies GitHub Actions workflows enforce least-privilege permissions, disable persisted checkout credentials, and pin third-party actions to commit SHAs.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const WF_DIR = path.join(REPO, '.github', 'workflows');

function workflowFiles() {
	return fs.readdirSync(WF_DIR)
		.filter((name) => name.endsWith('.yml') || name.endsWith('.yaml'))
		.sort()
		.map((name) => ({ name, text: fs.readFileSync(path.join(WF_DIR, name), 'utf8') }));
}

test('every workflow declares explicit top-level read-only permissions', () => {
	for (const { name, text } of workflowFiles()) {
		assert.match(text, /^permissions:\n  contents: read\n/m, `${name}: expected top-level permissions: contents: read`);
	}
});

test('every actions/checkout step sets persist-credentials: false', () => {
	for (const { name, text } of workflowFiles()) {
		const lines = text.split('\n');
		for (let i = 0; i < lines.length; i++) {
			const m = /^(\s*)(?:-\s+)?uses:\s*actions\/checkout@/.exec(lines[i]);
			if (!m) continue;
			const stepIndent = m[1].length + (lines[i].trimStart().startsWith('- ') ? 2 : 0);
			let foundPersistFalse = false;
			for (let j = i + 1; j < lines.length; j++) {
				const l = lines[j];
				if (!l.trim() || l.trimStart().startsWith('#')) continue;
				const ind = l.length - l.trimStart().length;
				if (ind < stepIndent || (ind === stepIndent && l.trimStart().startsWith('- '))) break;
				if (/^\s*persist-credentials:\s*false\b/.test(l)) {
					foundPersistFalse = true;
					break;
				}
			}
			assert.ok(foundPersistFalse, `${name}:${i + 1}: actions/checkout must set persist-credentials: false`);
		}
	}
});

test('every third-party GitHub Action uses a 40-char commit SHA', () => {
	for (const { name, text } of workflowFiles()) {
		const lines = text.split('\n');
		for (let i = 0; i < lines.length; i++) {
			const m = /^\s*(?:-\s+)?uses:\s*([^\s#]+)/.exec(lines[i]);
			if (!m) continue;
			const ref = m[1].replace(/^['"]|['"]$/g, '');
			if (ref.startsWith('./')) continue;
			assert.match(ref, /@[0-9a-f]{40}$/, `${name}:${i + 1}: action ${ref} must be pinned to a 40-hex commit SHA`);
		}
	}
});
