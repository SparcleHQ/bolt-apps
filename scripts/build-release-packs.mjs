#!/usr/bin/env node
// Builds and verifies signed .boltpack release artifacts plus SHA256SUMS.
// Supports either a PKCS#8 Ed25519 PEM file/string or a 64-hex raw Ed25519 seed.
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const SCRIPT_REALPATH = fs.realpathSync(fileURLToPath(import.meta.url));
const REPO = path.resolve(path.dirname(SCRIPT_REALPATH), '..');
const CLI = path.join(REPO, 'toolkit', 'bin', 'bolt-apps.mjs');
const APPS_DIR = path.join(REPO, 'apps');
const APP_ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const HEX_SEED_RE = /^[0-9a-fA-F]{64}$/;
const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?$/;
const ED25519_PKCS8_PREFIX = Buffer.from('302e020100300506032b657004220420', 'hex');
const CLI_TIMEOUT_MS = 120_000;
const CLI_MAX_BUFFER = 16 * 1024 * 1024;

function parseArgs(argv) {
	const opts = { out: null, version: null, key: null, apps: null };
	for (let i = 0; i < argv.length; i++) {
		const arg = argv[i];
		if (arg === '--out' || arg === '--version' || arg === '--key' || arg === '--apps') {
			const val = argv[i + 1];
			if (val === undefined || val.startsWith('--') || !val.trim()) {
				throw new Error(`missing or empty value for ${arg}`);
			}
			opts[arg.slice(2)] = val;
			i++;
		} else {
			throw new Error(`unknown argument: ${arg}`);
		}
	}
	return opts;
}

export function validateVersion(version) {
	const v = String(version || '').trim();
	if (v.length > 64 || !SEMVER_RE.test(v)) {
		throw new Error(`invalid version "${v}" (expected semver like 1.0.0)`);
	}
	return v;
}

export function loadEd25519PrivateKey(rawInput) {
	const trimmed = String(rawInput || '').trim();
	if (!trimmed) throw new Error('signing key is empty');
	let priv;
	if (HEX_SEED_RE.test(trimmed)) {
		const der = Buffer.concat([ED25519_PKCS8_PREFIX, Buffer.from(trimmed, 'hex')]);
		priv = crypto.createPrivateKey({ key: der, format: 'der', type: 'pkcs8' });
	} else {
		priv = crypto.createPrivateKey(trimmed);
	}
	if (priv.asymmetricKeyType !== 'ed25519') {
		throw new Error(`expected an ed25519 signing key, got ${priv.asymmetricKeyType}`);
	}
	return priv;
}

export function listAppIds(appsArg = null) {
	if (appsArg !== null && appsArg !== undefined) {
		const raw = String(appsArg).trim();
		if (!raw) throw new Error('--apps list is empty');
		const ids = raw.split(',').map((s) => s.trim()).filter(Boolean);
		if (ids.length === 0) throw new Error('--apps list is empty');
		for (const id of ids) {
			if (!APP_ID_RE.test(id)) throw new Error(`invalid app id: ${id}`);
			const appDir = path.join(APPS_DIR, id);
			if (!fs.existsSync(path.join(appDir, 'bolt-app.json'))) {
				throw new Error(`app not found or missing bolt-app.json: ${id}`);
			}
		}
		return [...new Set(ids)].sort();
	}
	const entries = fs.readdirSync(APPS_DIR, { withFileTypes: true });
	return entries
		.filter((e) => e.isDirectory() && APP_ID_RE.test(e.name) && fs.existsSync(path.join(APPS_DIR, e.name, 'bolt-app.json')))
		.map((e) => e.name)
		.sort();
}

export function sha256File(filePath) {
	return crypto.createHash('sha256').update(fs.readFileSync(filePath)).digest('hex');
}

function runCli(args, state) {
	return new Promise((resolve) => {
		const childEnv = { ...process.env };
		delete childEnv.BOLT_PACK_SIGNING_KEY;
		const child = spawn(process.execPath, [CLI, ...args], {
			cwd: REPO,
			env: childEnv,
			stdio: ['ignore', 'pipe', 'pipe'],
		});
		state.activeChild = child;

		const stdoutChunks = [];
		const stderrChunks = [];
		let outBytes = 0;
		let errBytes = 0;
		let spawnErr = null;
		let settled = false;

		const failOnce = (err) => {
			if (spawnErr) return;
			spawnErr = err;
			try {
				child.kill('SIGKILL');
			} catch { /* already exited */ }
		};

		const finish = (status, signal) => {
			if (settled) return;
			settled = true;
			clearTimeout(timer);
			if (state.activeChild === child) state.activeChild = null;
			const stdout = Buffer.concat(stdoutChunks).toString('utf8');
			const stderr = Buffer.concat(stderrChunks).toString('utf8');
			resolve({ status, signal, stdout, stderr, error: spawnErr });
		};

		const timer = setTimeout(() => {
			failOnce(new Error(`CLI timed out after ${CLI_TIMEOUT_MS}ms`));
		}, CLI_TIMEOUT_MS);

		child.stdout.on('data', (chunk) => {
			outBytes += chunk.length;
			if (outBytes > CLI_MAX_BUFFER) {
				failOnce(new Error('CLI stdout exceeded max buffer'));
				return;
			}
			stdoutChunks.push(chunk);
		});
		child.stderr.on('data', (chunk) => {
			errBytes += chunk.length;
			if (errBytes > CLI_MAX_BUFFER) {
				failOnce(new Error('CLI stderr exceeded max buffer'));
				return;
			}
			stderrChunks.push(chunk);
		});
		child.on('error', (err) => {
			spawnErr = err;
			finish(null, null);
		});
		child.on('close', (code, signal) => finish(code, signal));
	});
}

function formatSpawnFailure(res) {
	const parts = [];
	if (res.error) parts.push(`error: ${res.error.message}`);
	if (res.signal) parts.push(`signal: ${res.signal}`);
	const out = (res.stderr || res.stdout || '').trim();
	if (out) parts.push(out);
	return parts.join('; ') || `exit ${res.status}`;
}

export async function buildReleasePacks(opts) {
	if (!opts.out) throw new Error('--out <dir> is required');
	const version = validateVersion(opts.version ?? '1.0.0');
	const hasKeyFile = opts.key !== null && opts.key !== undefined;
	const rawKey = hasKeyFile
		? fs.readFileSync(opts.key, 'utf8')
		: (process.env.BOLT_PACK_SIGNING_KEY || '');
	if (!rawKey.trim()) {
		throw new Error('no signing key provided (pass --key <file> or set BOLT_PACK_SIGNING_KEY)');
	}
	const priv = loadEd25519PrivateKey(rawKey);
	const ids = listAppIds(opts.apps);
	if (ids.length === 0) throw new Error('no apps found to pack');

	const outDir = path.resolve(opts.out);
	fs.mkdirSync(outDir, { recursive: true });

	let tmpDir = null;
	let stageDir = null;
	let shuttingDown = false;
	const state = { activeChild: null };
	const cleanupTmp = () => {
		if (tmpDir) {
			try {
				fs.rmSync(tmpDir, { recursive: true, force: true, maxRetries: 3, retryDelay: 50 });
			} catch (err) {
				console.error(`cleanup tmp key failed: ${err instanceof Error ? err.message : String(err)}`);
			}
		}
		if (stageDir) {
			try {
				fs.rmSync(stageDir, { recursive: true, force: true, maxRetries: 3, retryDelay: 50 });
			} catch (err) {
				console.error(`cleanup stage failed: ${err instanceof Error ? err.message : String(err)}`);
			}
		}
	};
	const makeSignalHandler = (exitCode) => () => {
		if (shuttingDown) return;
		shuttingDown = true;
		const finish = () => {
			cleanupTmp();
			process.exit(exitCode);
		};
		const child = state.activeChild;
		if (child && child.exitCode === null && child.signalCode === null) {
			const guard = setTimeout(finish, 1000);
			child.once('close', () => {
				clearTimeout(guard);
				finish();
			});
			try {
				child.kill('SIGKILL');
			} catch {
				clearTimeout(guard);
				finish();
			}
			return;
		}
		finish();
	};
	const onSigInt = makeSignalHandler(130);
	const onSigTerm = makeSignalHandler(143);
	const onSigHup = makeSignalHandler(129);
	process.on('SIGINT', onSigInt);
	process.on('SIGTERM', onSigTerm);
	process.on('SIGHUP', onSigHup);
	try {
		tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bolt-release-key-'));
		const tmpKeyFile = path.join(tmpDir, 'signing-key');
		stageDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bolt-release-stage-'));
		fs.chmodSync(tmpDir, 0o700);
		fs.writeFileSync(tmpKeyFile, priv.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });
		fs.chmodSync(tmpKeyFile, 0o600);

		const built = [];
		for (const id of ids) {
			const appDir = path.join(APPS_DIR, id);
			const filename = `${id}.boltpack`;
			const packPath = path.join(stageDir, filename);
			const packRes = await runCli([
				'pack',
				appDir,
				'--allow-tier3',
				'--key',
				tmpKeyFile,
				'--version',
				version,
				'--out',
				packPath,
			], state);
			if (packRes.status !== 0 || packRes.error) {
				throw new Error(`pack failed for ${id}: ${formatSpawnFailure(packRes)}`);
			}
			const verifyRes = await runCli(['verify', packPath, '--json'], state);
			let parsed;
			try {
				parsed = JSON.parse(verifyRes.stdout || '{}');
			} catch {
				throw new Error(`verify returned non-JSON for ${id}: ${formatSpawnFailure(verifyRes)}`);
			}
			if (verifyRes.status !== 0 || verifyRes.error || parsed?.ok !== true) {
				throw new Error(`verify failed for ${id}: ${formatSpawnFailure(verifyRes)}`);
			}
			built.push(filename);
		}

		const sorted = built.slice().sort();
		const lines = sorted.map((name) => `${sha256File(path.join(stageDir, name))}  ${name}`);
		fs.writeFileSync(path.join(stageDir, 'SHA256SUMS'), lines.join('\n') + '\n', 'utf8');
		const outputs = [...sorted, 'SHA256SUMS'];
		for (const name of outputs) {
			const dest = path.join(outDir, name);
			try {
				const st = fs.lstatSync(dest);
				if (st.isDirectory()) {
					throw new Error(`destination path is a directory: ${dest}`);
				}
			} catch (err) {
				if (err && err.code !== 'ENOENT') throw err;
			}
		}
		const stagedSiblings = [];
		try {
			const nonce = `${process.pid}-${crypto.randomBytes(4).toString('hex')}`;
			for (const name of outputs) {
				const sibling = path.join(outDir, `.${name}.tmp-${nonce}`);
				stagedSiblings.push({ sibling, dest: path.join(outDir, name) });
				fs.copyFileSync(path.join(stageDir, name), sibling);
			}
			for (const { sibling, dest } of stagedSiblings) {
				fs.renameSync(sibling, dest);
			}
		} catch (err) {
			for (const { sibling } of stagedSiblings) {
				try {
					fs.rmSync(sibling, { force: true });
				} catch { /* best-effort cleanup */ }
			}
			throw err;
		}
		const keepSet = new Set(sorted);
		for (const entry of fs.readdirSync(outDir, { withFileTypes: true })) {
			if (entry.name.endsWith('.boltpack') && !keepSet.has(entry.name)) {
				const fp = path.join(outDir, entry.name);
				if (entry.isFile() || entry.isSymbolicLink()) fs.unlinkSync(fp);
			}
		}
		return { outDir, version, packs: sorted };
	} finally {
		process.off('SIGINT', onSigInt);
		process.off('SIGTERM', onSigTerm);
		process.off('SIGHUP', onSigHup);
		cleanupTmp();
	}
}

async function main() {
	const opts = parseArgs(process.argv.slice(2));
	const res = await buildReleasePacks(opts);
	console.log(`Built and verified ${res.packs.length} pack(s) at version ${res.version} in ${res.outDir}`);
}

function isMainModule() {
	if (!process.argv[1]) return false;
	try {
		return SCRIPT_REALPATH === fs.realpathSync(process.argv[1]);
	} catch {
		return false;
	}
}

if (isMainModule()) {
	main().catch((err) => {
		console.error(`build-release-packs: ${err instanceof Error ? err.message : String(err)}`);
		process.exit(2);
	});
}
