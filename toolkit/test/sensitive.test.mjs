// Run: node --test toolkit/test/sensitive.test.mjs
// Tests for the built-in gallery sensitivity scanner (sensitive_secret, sensitive_email, sensitive_internal_url)
// and its --personal bypass. All test secrets, emails, and internal hosts are constructed dynamically.
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { findSensitive, isInternalHost, scanSensitive } from '../lib/sensitive.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../..');
const CLI = path.resolve(HERE, '../bin/bolt-apps.mjs');
const run = (cwd, ...a) => spawnSync(process.execPath, [CLI, ...a], { cwd, encoding: 'utf8' });
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'bolt-sensitive-'));

const ip = (...octets) => octets.join('.');
const internalDomain = (...parts) => parts.join('.');
const emailAddr = (user, domain) => `${user}@${domain}`;
const pemHeader = (kind = '') => ['-----BEGIN', kind ? ` ${kind}` : '', ' PRIVATE KEY-----'].join('');

test('sensitive_secret: detects high-signal tokens, PEM headers, and JWTs while ignoring sk-demo placeholders', () => {
	const secrets = [
		'ghp_' + 'a1B2c3D4e5'.repeat(4).slice(0, 36),
		'gho_' + 'x9Y8z7W6v5'.repeat(4).slice(0, 36),
		'ghu_' + 'm1N2o3P4q5'.repeat(4).slice(0, 36),
		'ghs_' + 'r1S2t3U4v5'.repeat(4).slice(0, 36),
		'ghr_' + 'k1L2m3N4o5'.repeat(4).slice(0, 36),
		'github_pat_' + '1234567890abcdefghij_klmnop',
		'sk-' + 'proj-abcdef1234567890ghijkl',
		'sk_live_' + '1234567890abcdefghijklmn',
		'rk_live_' + '1234567890abcdefghijklmn',
		'pk_live_' + '1234567890abcdefghijklmn',
		'AKIA' + '0123456789ABCDEF',
		'xoxb-' + '1234567890-abcdef1234',
		'xoxp-' + '9876543210-zyxwvu9876',
		'AIza' + 'AbCdEfGhIjKlMnOpQrStUvWxYz012345678',
		pemHeader(),
		pemHeader('RSA'),
		pemHeader('EC'),
		pemHeader('OPENSSH'),
		pemHeader('DSA'),
		['eyJ' + 'hbGciOiJIUzI1NiJ9', 'eyJ' + 'zdWIiOiIxMjM0NTY3ODkwIn0', 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'].join('.'),
	];
	for (const s of secrets) {
		const found = findSensitive(`token=${s}`);
		assert.ok(found.some((f) => f.code === 'sensitive_secret'), `expected sensitive_secret for ${s.slice(0, 12)}...`);
		const lintFindings = scanSensitive(`token=${s}`, 'README.md');
		assert.equal(lintFindings.length, 1);
		assert.equal(lintFindings[0].code, 'sensitive_secret');
		assert.ok(!lintFindings[0].message.includes(s), 'must not echo raw secret in lint message');
	}

	// Harmless demo/example placeholders and vault-slot-demo YAML must not trigger false positives.
	for (const ok of [
		'placeholder: "sk-demo-..."',
		'placeholder: "sk-demo-' + 'a'.repeat(24) + '"',
		'placeholder: "sk-example-' + 'a'.repeat(24) + '"',
		'placeholder: "sk-your-key-here"',
	]) {
		assert.deepEqual(findSensitive(ok), [], ok);
	}
	const vaultDemoYaml = fs.readFileSync(path.join(REPO, 'kit/examples/vault-slot-demo/utilities/vault-slot-demo.yaml'), 'utf8');
	assert.deepEqual(findSensitive(vaultDemoYaml), []);
});

test('sensitive_email: flags real emails and allows RFC 2606 example domains and noreply addresses', () => {
	const bad = [
		emailAddr('alex', internalDomain('acme', 'io')),
		emailAddr('jane.doe', internalDomain('company', 'com')),
	];
	for (const e of bad) {
		const found = findSensitive(`contact ${e} for help`);
		assert.deepEqual(found.map((f) => f.code), ['sensitive_email'], e);
	}

	const good = [
		emailAddr('alice', 'example.com'),
		emailAddr('bob', 'sub.example.org'),
		emailAddr('carol', 'example.net'),
		emailAddr('noreply', internalDomain('github', 'com')),
		emailAddr('noreply', internalDomain('acme', 'io')),
		emailAddr('12345+dev', 'users.noreply.github.com'),
	];
	for (const e of good) {
		assert.deepEqual(findSensitive(`contact ${e} for help`), [], e);
	}
});

test('sensitive_internal_url: flags private, local, suffix, and loopback URLs across http(s)/ws(s)', () => {
	const internalUrls = [
		`https://${internalDomain('api', 'corp', 'local')}/v1`,
		`https://${internalDomain('wiki', 'internal')}/docs`,
		`https://${internalDomain('jira', 'corp')}/browse`,
		`http://${internalDomain('nas', 'lan')}:8080/files`,
		`https://${internalDomain('portal', 'intranet')}/home`,
		`http://${internalDomain('router', 'home', 'arpa')}/status`,
		`http://${internalDomain('printer', 'localdomain')}/jobs`,
		`http://${ip(10, 0, 1, 25)}/health`,
		`https://${ip(172, 16, 0, 5)}/api`,
		`https://${ip(172, 31, 255, 1)}/api`,
		`http://${ip(192, 168, 1, 50)}:3000`,
		`http://${ip(169, 254, 169, 254)}/latest/meta-data/`,
		'http://localhost:8080/api',
		'ws://localhost:18644/ws',
		`http://${ip(127, 0, 0, 1)}:11434/api/tags`,
		`wss://${ip(127, 0, 0, 1)}:8443/stream`,
		'http://[::1]:8080/rpc',
		'wss://[::1]:9000/ws',
	];
	for (const u of internalUrls) {
		const found = findSensitive(`endpoint: ${u}`);
		assert.deepEqual(found.map((f) => f.code), ['sensitive_internal_url'], u);
	}

	const publicUrls = [
		'https://api.github.com/repos',
		'wss://stream.example.com/ws',
		`https://${ip(172, 15, 0, 1)}/ok`,
		`https://${ip(172, 32, 0, 1)}/ok`,
		`https://${ip(8, 8, 8, 8)}/dns-query`,
	];
	for (const u of publicUrls) {
		assert.deepEqual(findSensitive(`endpoint: ${u}`), [], u);
	}
	assert.equal(isInternalHost('localhost:3000'), true);
	assert.equal(isInternalHost('[::1]:8080'), true);
	assert.equal(isInternalHost('api.github.com'), false);
});

test('all 5 existing apps/* pass gallery lint with zero findings', () => {
	for (const name of ['caniuse-search', 'clean-list', 'csv-to-markdown', 'cve-lookup', 'unique-errors']) {
		const r = run(REPO, 'lint', `apps/${name}`, '--json');
		assert.equal(r.status, 0, `${name}: ${r.stdout}${r.stderr}`);
		const j = JSON.parse(r.stdout);
		assert.deepEqual(j.reports[0].findings, [], `${name} findings`);
	}
});

test('gallery lint scans bolt-app.json, README.md, snippets/*, search_engines/*, and utilities/*, and --personal bypasses', () => {
	const d = tmp();
	assert.equal(run(d, 'new', 'demo-scan', '--type', 'transform', '--author', 'Tester').status, 0);
	const appDir = path.join(d, 'apps', 'demo-scan');
	const ghSecret = 'ghp_' + 'a1B2c3D4e5'.repeat(4).slice(0, 36);
	const realEmail = emailAddr('dev', internalDomain('acme', 'io'));
	const internalUrl = `https://${internalDomain('portal', 'internal')}/api`;

	// 1. Secret in README.md + email in bolt-app.json + internal URL in utilities/*.yaml
	const readmePath = path.join(appDir, 'README.md');
	const origReadme = fs.readFileSync(readmePath, 'utf8');
	fs.writeFileSync(readmePath, origReadme + `\nToken: ${ghSecret}\n`);
	const listingPath = path.join(appDir, 'bolt-app.json');
	const origListing = fs.readFileSync(listingPath, 'utf8');
	const listing = JSON.parse(origListing);
	listing.summary = `Contact ${realEmail}`;
	fs.writeFileSync(listingPath, JSON.stringify(listing, null, 2));
	const yamlPath = path.join(appDir, 'utilities', 'demo-scan.yaml');
	const origYaml = fs.readFileSync(yamlPath, 'utf8');
	fs.writeFileSync(yamlPath, origYaml + `actions:\n  - { id: open, kind: url, label: Open, url_template: "${internalUrl}" }\n`);

	const r = run(d, 'lint', 'apps/demo-scan', '--json');
	assert.equal(r.status, 1);
	const findings = JSON.parse(r.stdout).reports[0].findings;
	assert.ok(findings.some((f) => f.code === 'sensitive_secret' && f.path === 'README.md'));
	assert.ok(findings.some((f) => f.code === 'sensitive_email' && f.path === 'bolt-app.json'));
	assert.ok(findings.some((f) => f.code === 'sensitive_internal_url' && f.path === 'utilities/demo-scan.yaml'));
	assert.ok(!r.stdout.includes(ghSecret), 'raw secret must not appear in lint stdout');
	assert.ok(!r.stderr.includes(ghSecret), 'raw secret must not appear in lint stderr');

	// --personal bypasses sensitivity scanning.
	fs.writeFileSync(yamlPath, origYaml);
	const p = run(d, 'lint', 'apps/demo-scan', '--personal', '--json');
	assert.equal(p.status, 0, p.stdout + p.stderr);
	assert.ok(!JSON.parse(p.stdout).reports[0].findings.some((f) => f.code.startsWith('sensitive_')));

	// 2. snippets/* and search_engines/* are also scanned in gallery mode.
	const snDir = tmp();
	assert.equal(run(snDir, 'new', 'demo-snip', '--type', 'snippet', '--author', 'Tester').status, 0);
	const snFile = path.join(snDir, 'apps', 'demo-snip', 'snippets', 'demo-snip.json');
	const snObj = JSON.parse(fs.readFileSync(snFile, 'utf8'));
	snObj.content = `Email ${realEmail} at http://localhost:3000`;
	fs.writeFileSync(snFile, JSON.stringify(snObj, null, 2));
	const sr = run(snDir, 'lint', 'apps/demo-snip', '--json');
	assert.equal(sr.status, 1);
	const sCodes = JSON.parse(sr.stdout).reports[0].findings.map((f) => f.code);
	assert.ok(sCodes.includes('sensitive_email'));
	assert.ok(sCodes.includes('sensitive_internal_url'));

	const seDir = tmp();
	assert.equal(run(seDir, 'new', 'demo-search', '--type', 'search', '--author', 'Tester').status, 0);
	const seFile = path.join(seDir, 'apps', 'demo-search', 'search_engines', 'demosearch.json');
	const seObj = JSON.parse(fs.readFileSync(seFile, 'utf8'));
	seObj.urlTemplate = `https://${ip(192, 168, 1, 10)}/search?q={q}`;
	fs.writeFileSync(seFile, JSON.stringify(seObj, null, 2));
	const ser = run(seDir, 'lint', 'apps/demo-search', '--json');
	assert.equal(ser.status, 1);
	assert.ok(JSON.parse(ser.stdout).reports[0].findings.some((f) => f.code === 'sensitive_internal_url' && f.path === 'search_engines/demosearch.json'));
});
