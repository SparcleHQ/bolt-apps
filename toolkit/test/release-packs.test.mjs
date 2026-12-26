// Run: node --test toolkit/test/release-packs.test.mjs
// Verifies scripts/build-release-packs.mjs and .github/workflows/release-packs.yml.
import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const SCRIPT = path.join(REPO, 'scripts', 'build-release-packs.mjs');
const CLI = path.join(REPO, 'toolkit', 'bin', 'bolt-apps.mjs');
const WORKFLOW = path.join(REPO, '.github', 'workflows', 'release-packs.yml');
const DASH = new RegExp(`[${String.fromCharCode(0x2013)}${String.fromCharCode(0x2014)}]`);

function mkTmp(prefix) {
	return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

function listTempKeyDirs() {
	return fs.readdirSync(os.tmpdir()).filter((n) => n.startsWith('bolt-release-key-'));
}

function extractBundleJson(packPath) {
	const tar = zlib.gunzipSync(fs.readFileSync(packPath));
	let off = 0;
	while (off + 512 <= tar.length) {
		const hdr = tar.subarray(off, off + 512);
		if (hdr.every((b) => b === 0)) break;
		const name = hdr.subarray(0, 100).toString('utf8').replace(/\0.*$/s, '');
		const sizeRaw = hdr.subarray(124, 136).toString('utf8').replace(/\0.*$/s, '').trim() || '0';
		const size = parseInt(sizeRaw, 8);
		off += 512;
		if (name === 'bundle.json') {
			return JSON.parse(tar.subarray(off, off + size).toString('utf8'));
		}
		off += Math.ceil(size / 512) * 512;
	}
	throw new Error('bundle.json not found in pack');
}

function sha256Hex(filePath) {
	return crypto.createHash('sha256').update(fs.readFileSync(filePath)).digest('hex');
}

test('builds and verifies subset of apps with an Ed25519 PEM key and writes matching SHA256SUMS', () => {
	const dir = mkTmp('rp-pem-');
	const outDir = path.join(dir, 'dist');
	const keyPath = path.join(dir, 'ed25519.key');
	const beforeTmp = new Set(listTempKeyDirs());
	try {
		const { privateKey } = crypto.generateKeyPairSync('ed25519');
		fs.writeFileSync(keyPath, privateKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });

		const r = spawnSync(
			process.execPath,
			[SCRIPT, '--out', outDir, '--version', '1.2.3', '--key', keyPath, '--apps', 'comp,stripe,clean-list,boot-note,ollama-live'],
			{ cwd: REPO, encoding: 'utf8' },
		);
		assert.equal(r.status, 0, r.stderr || r.stdout);

		const expected = ['boot-note.boltpack', 'clean-list.boltpack', 'comp.boltpack', 'ollama-live.boltpack', 'stripe.boltpack'];
		for (const name of expected) {
			const fp = path.join(outDir, name);
			assert.ok(fs.existsSync(fp), `${name} missing`);
			const vr = spawnSync(process.execPath, [CLI, 'verify', fp, '--json'], { cwd: REPO, encoding: 'utf8' });
			assert.equal(vr.status, 0, vr.stderr || vr.stdout);
			assert.equal(JSON.parse(vr.stdout).ok, true);
		}

		const sums = fs.readFileSync(path.join(outDir, 'SHA256SUMS'), 'utf8').trim().split('\n');
		assert.equal(sums.length, 5);
		sums.forEach((line, idx) => {
			const [hash, name] = line.split('  ');
			assert.equal(name, expected[idx]);
			assert.equal(hash, sha256Hex(path.join(outDir, name)));
		});

		const leftovers = listTempKeyDirs().filter((n) => !beforeTmp.has(n));
		assert.deepEqual(leftovers, []);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('supports 64-hex Ed25519 seed via BOLT_PACK_SIGNING_KEY env var and matches derived pubkey', () => {
	const dir = mkTmp('rp-hex-');
	const outDir = path.join(dir, 'dist');
	const beforeTmp = new Set(listTempKeyDirs());
	try {
		const seed = crypto.randomBytes(32);
		const prefix = Buffer.from('302e020100300506032b657004220420', 'hex');
		const priv = crypto.createPrivateKey({ key: Buffer.concat([prefix, seed]), format: 'der', type: 'pkcs8' });
		const spki = crypto.createPublicKey(priv).export({ type: 'spki', format: 'der' });
		const expectedPubHex = spki.subarray(spki.length - 32).toString('hex');

		const r = spawnSync(
			process.execPath,
			[SCRIPT, '--out', outDir, '--version', '1.0.0', '--apps', 'clean-list'],
			{
				cwd: REPO,
				encoding: 'utf8',
				env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed.toString('hex') },
			},
		);
		assert.equal(r.status, 0, r.stderr || r.stdout);

		const bundle = extractBundleJson(path.join(outDir, 'clean-list.boltpack'));
		assert.equal(bundle.signer_pubkey, expectedPubHex);

		const vr = spawnSync(process.execPath, [CLI, 'verify', path.join(outDir, 'clean-list.boltpack'), '--json'], { cwd: REPO, encoding: 'utf8' });
		assert.equal(vr.status, 0, vr.stderr || vr.stdout);
		assert.equal(JSON.parse(vr.stdout).ok, true);

		const leftovers = listTempKeyDirs().filter((n) => !beforeTmp.has(n));
		assert.deepEqual(leftovers, []);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('rejects missing key, invalid semver, and non-Ed25519 keys without leaking temp key dirs', () => {
	const dir = mkTmp('rp-bad-');
	const outDir = path.join(dir, 'dist');
	const rsaPath = path.join(dir, 'rsa.key');
	const beforeTmp = new Set(listTempKeyDirs());
	try {
		const envNoKey = { ...process.env };
		delete envNoKey.BOLT_PACK_SIGNING_KEY;
		const missing = spawnSync(process.execPath, [SCRIPT, '--out', outDir, '--version', '1.0.0', '--apps', 'clean-list'], {
			cwd: REPO,
			encoding: 'utf8',
			env: envNoKey,
		});
		assert.notEqual(missing.status, 0);

		for (const v of ['not-a-version', '1.0.0-', '1.0.0-alpha..1', '1.0.0-.rc', '1.0.0-01', '1.0.0-alpha.01', '01.02.03']) {
			const badVer = spawnSync(process.execPath, [SCRIPT, '--out', outDir, '--version', v, '--apps', 'clean-list'], {
				cwd: REPO,
				encoding: 'utf8',
				env: { ...envNoKey, BOLT_PACK_SIGNING_KEY: crypto.randomBytes(32).toString('hex') },
			});
			assert.notEqual(badVer.status, 0, `expected rejection for version ${v}`);
		}

		for (const badId of ['', '   ', '../foo', 'foo/bar', 'UNKNOWN']) {
			const badApp = spawnSync(process.execPath, [SCRIPT, '--out', outDir, '--version', '1.0.0', '--apps', badId], {
				cwd: REPO,
				encoding: 'utf8',
				env: { ...envNoKey, BOLT_PACK_SIGNING_KEY: crypto.randomBytes(32).toString('hex') },
			});
			assert.notEqual(badApp.status, 0, `expected rejection for app id ${badId}`);
		}

		const { privateKey: rsaKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
		fs.writeFileSync(rsaPath, rsaKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });
		const badKey = spawnSync(process.execPath, [SCRIPT, '--out', outDir, '--version', '1.0.0', '--key', rsaPath, '--apps', 'clean-list'], {
			cwd: REPO,
			encoding: 'utf8',
		});
		assert.notEqual(badKey.status, 0);

		for (const badSeed of ['not-a-valid-key', 'abcd'.repeat(15), 'zz'.repeat(32)]) {
			const badText = spawnSync(process.execPath, [SCRIPT, '--out', outDir, '--version', '1.0.0', '--apps', 'clean-list'], {
				cwd: REPO,
				encoding: 'utf8',
				env: { ...envNoKey, BOLT_PACK_SIGNING_KEY: badSeed },
			});
			assert.notEqual(badText.status, 0, `expected rejection for bad key ${badSeed.slice(0, 12)}`);
		}

		const leftovers = listTempKeyDirs().filter((n) => !beforeTmp.has(n));
		assert.deepEqual(leftovers, []);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});

test('release-packs workflow pins actions by SHA, avoids input injection, and has no em/en dashes', () => {
	assert.ok(fs.existsSync(WORKFLOW), 'release-packs.yml is missing');
	const yml = fs.readFileSync(WORKFLOW, 'utf8');
	assert.ok(!DASH.test(yml), 'release-packs.yml contains an em or en dash');
	assert.ok(!DASH.test(fs.readFileSync(SCRIPT, 'utf8')), 'build-release-packs.mjs contains an em or en dash');

	assert.match(yml, /actions\/checkout@[0-9a-f]{40}\b/);
	assert.match(yml, /actions\/setup-node@[0-9a-f]{40}\b/);

	const lines = yml.split('\n');
	for (let i = 0; i < lines.length; i++) {
		const m = /^(\s*)run:\s*(.*)$/.exec(lines[i]);
		if (!m) continue;
		const indent = m[1].length;
		const block = [m[2]];
		for (let j = i + 1; j < lines.length; j++) {
			if (lines[j].trim() === '') continue;
			const curIndent = /^(\s*)/.exec(lines[j])[1].length;
			if (curIndent <= indent) break;
			block.push(lines[j]);
		}
		assert.ok(!/\$\{\{/.test(block.join('\n')), 'expression interpolated directly inside run block');
	}
	assert.match(yml, /timeout-minutes:/);
	assert.match(yml, /--target\s+"\$TARGET_SHA"/);
	assert.match(yml, /tag_status.*!=.*"404"/);
	assert.match(yml, /node --test toolkit\/test\/\*\.test\.mjs/);
	assert.match(yml, /BOLT_PACK_SIGNING_KEY/);
	assert.match(yml, /packs-v\[0-9\]/);
	assert.match(yml, /refs\/heads\/main/);
	assert.match(yml, /#VERSION.*-gt\s+64/);
});

test('cleans up temp signing key directory on post-mkdtempSync failure and SIGTERM', async () => {
	const dir = mkTmp('rp-clean-');
	const isolatedTmp = path.join(dir, 'tmp');
	fs.mkdirSync(isolatedTmp);
	const goodOut = path.join(dir, 'dist');
	const seed = crypto.randomBytes(32).toString('hex');
	const listIn = (root) => fs.readdirSync(root).filter((n) => n.startsWith('bolt-release-key-') || n.startsWith('bolt-release-stage-'));
	try {
		// Force pre-commit failure with 2 apps (directory blocks clean-list.boltpack) and verify boot-note.boltpack is NOT written.
		const outFail = path.join(dir, 'out-fail');
		fs.mkdirSync(path.join(outFail, 'clean-list.boltpack'), { recursive: true });
		const failRes = spawnSync(
			process.execPath,
			[SCRIPT, '--out', outFail, '--version', '1.0.0', '--apps', 'boot-note,clean-list'],
			{ cwd: REPO, encoding: 'utf8', env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed, TMPDIR: isolatedTmp } },
		);
		assert.notEqual(failRes.status, 0);
		assert.equal(fs.existsSync(path.join(outFail, 'boot-note.boltpack')), false);
		assert.deepEqual(listIn(isolatedTmp), []);

		// Poll isolated TMPDIR until the temp signing-key directory exists, then send SIGTERM and verify exit 143 + cleanup.
		const exitCode = await new Promise((resolve, reject) => {
			const child = spawn(
				process.execPath,
				[SCRIPT, '--out', goodOut, '--version', '1.0.0', '--apps', 'comp,stripe,mercury,cloudflare,around,sky-watch'],
				{ cwd: REPO, env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed, TMPDIR: isolatedTmp }, stdio: 'ignore' },
			);
			let killed = false;
			const poll = setInterval(() => {
				if (!killed && fs.readdirSync(isolatedTmp).some((n) => n.startsWith('bolt-release-key-'))) {
					killed = true;
					clearInterval(poll);
					child.kill('SIGTERM');
				}
			}, 10);
			const guard = setTimeout(() => {
				clearInterval(poll);
				try { child.kill('SIGKILL'); } catch { /* ignore */ }
				reject(new Error('timed out waiting for bolt-release-key-* dir before SIGTERM'));
			}, 10_000);
			child.on('close', (c, sig) => {
				clearInterval(poll);
				clearTimeout(guard);
				resolve(killed ? c : `unexpected-exit-${c}-${sig}`);
			});
		});
		assert.equal(exitCode, 143);
		assert.deepEqual(listIn(isolatedTmp), []);

		// Reusing an existing outDir removes stale .boltpack files excluded from the new SHA256SUMS.
		const reuseOut = path.join(dir, 'reuse');
		fs.mkdirSync(reuseOut);
		fs.writeFileSync(path.join(reuseOut, 'stale.boltpack'), 'stale');
		const reuseRes = spawnSync(
			process.execPath,
			[SCRIPT, '--out', reuseOut, '--version', '1.0.0', '--apps', 'clean-list'],
			{ cwd: REPO, encoding: 'utf8', env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed, TMPDIR: isolatedTmp } },
		);
		assert.equal(reuseRes.status, 0, reuseRes.stderr || reuseRes.stdout);
		assert.equal(fs.existsSync(path.join(reuseOut, 'stale.boltpack')), false);
		assert.equal(fs.existsSync(path.join(reuseOut, 'clean-list.boltpack')), true);

		// Symlink at destination must be replaced atomically, never followed.
		const outsideTarget = path.join(dir, 'outside-target');
		fs.writeFileSync(outsideTarget, 'ORIGINAL');
		const symOut = path.join(dir, 'sym-out');
		fs.mkdirSync(symOut);
		fs.symlinkSync(outsideTarget, path.join(symOut, 'clean-list.boltpack'));
		const symRes = spawnSync(
			process.execPath,
			[SCRIPT, '--out', symOut, '--version', '1.0.0', '--apps', 'clean-list'],
			{ cwd: REPO, encoding: 'utf8', env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed, TMPDIR: isolatedTmp } },
		);
		assert.equal(symRes.status, 0, symRes.stderr || symRes.stdout);
		assert.equal(fs.readFileSync(outsideTarget, 'utf8'), 'ORIGINAL');
		assert.equal(fs.lstatSync(path.join(symOut, 'clean-list.boltpack')).isSymbolicLink(), false);

		// Explicit empty --version or --key must fail instead of falling back to default/env.
		const emptyVer = spawnSync(
			process.execPath,
			[SCRIPT, '--out', goodOut, '--version', '', '--apps', 'clean-list'],
			{ cwd: REPO, encoding: 'utf8', env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed, TMPDIR: isolatedTmp } },
		);
		assert.notEqual(emptyVer.status, 0);
		const emptyKey = spawnSync(
			process.execPath,
			[SCRIPT, '--out', goodOut, '--key', '', '--apps', 'clean-list'],
			{ cwd: REPO, encoding: 'utf8', env: { ...process.env, BOLT_PACK_SIGNING_KEY: seed, TMPDIR: isolatedTmp } },
		);
		assert.notEqual(emptyKey.status, 0);
	} finally {
		fs.rmSync(dir, { recursive: true, force: true });
	}
});
