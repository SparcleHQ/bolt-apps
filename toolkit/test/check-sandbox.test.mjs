// Pass 14 sandbox hardening tests for toolkit/lib/check.mjs runScript().
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { buildMacosCheckSbpl, canUseLinuxUnshare, runScript } from '../lib/check.mjs';
import { pythonCmd } from '../lib/python.mjs';

test('buildMacosCheckSbpl denies network and sensitive real-home paths while preserving temp/app dirs', () => {
	const fakeHome = path.resolve('/var/tmp/alice-home');
	const fakeAppDir = path.join(fakeHome, 'apps', 'demo');
	const sbpl = buildMacosCheckSbpl({
		realHome: fakeHome,
		cwd: '/var/folders/xx/bolt-apps-check-1/home',
		appDir: fakeAppDir,
		sharedDir: '/var/folders/xx/bolt-apps-shared',
	});
	assert.match(sbpl, /\(deny network\*\)/);
	assert.ok(sbpl.includes(`(deny file-write* (subpath "${fakeHome}"))`));
	for (const rel of [
		'.ssh', '.aws', '.bolt', '.bolt-iso', '.gnupg', '.kube', '.docker',
		'.cargo', '.claude', '.cursor', '.config', 'Library/Keychains',
	]) {
		assert.ok(sbpl.includes(path.join(fakeHome, rel)), `missing deny for ${rel}`);
	}
	assert.match(sbpl, /Library\/Application Support\/Bolt/);
	assert.ok(sbpl.includes(fakeAppDir));
});

test('runScript blocks network connections and sensitive realHome reads while allowing app fixtures', async (t) => {
	if (process.platform !== 'darwin' && process.platform !== 'linux') {
		t.skip(`sandbox wrapper applies to macOS/Linux (host=${process.platform})`);
		return;
	}
	if (process.platform === 'linux' && !canUseLinuxUnshare()) {
		t.skip('unprivileged unshare -r -n unavailable on this Linux kernel/AppArmor config');
		return;
	}
	const pyc = pythonCmd();
	if (!pyc) {
		t.skip('python3 not available');
		return;
	}
	const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'bolt-check-sb-'));
	const fakeRealHome = path.join(tmp, 'real-home');
	const fakeSsh = path.join(fakeRealHome, '.ssh');
	const caseTmp = path.join(tmp, 'case');
	const caseHome = path.join(caseTmp, 'home');
	const appDir = path.join(tmp, 'app');
	const scriptsDir = path.join(appDir, 'scripts');
	fs.mkdirSync(fakeSsh, { recursive: true });
	fs.mkdirSync(caseHome, { recursive: true });
	fs.mkdirSync(scriptsDir, { recursive: true });
	fs.writeFileSync(path.join(fakeSsh, 'secret_key'), 'TOP_SECRET_SSH');
	fs.writeFileSync(path.join(appDir, 'fixture.txt'), 'app-fixture-ok');

	const srv = net.createServer((s) => s.end());
	await new Promise((resolve) => srv.listen(0, '127.0.0.1', resolve));
	const port = srv.address().port;

	const scriptPath = path.join(scriptsDir, 'probe.py');
	fs.writeFileSync(scriptPath, `
import json, os, socket, sys

out = {"fixture": open(sys.argv[2]).read().strip()}
try:
    with socket.create_connection(("127.0.0.1", int(sys.argv[1])), timeout=2):
        out["net"] = "ALLOWED"
except Exception as e:
    out["net"] = f"BLOCKED:{type(e).__name__}"

try:
    out["ssh"] = open(sys.argv[3]).read().strip()
except Exception as e:
    out["ssh"] = f"BLOCKED:{type(e).__name__}"

try:
    p = os.path.join(sys.argv[4], "pwned.txt")
    open(p, "w").write("x")
    out["home_write"] = "ALLOWED"
except Exception as e:
    out["home_write"] = f"BLOCKED:{type(e).__name__}"

print(json.dumps(out))
`);

	try {
		const res = await runScript(
			[pyc.cmd, ...pyc.args],
			scriptPath,
			process.platform === 'darwin' ? 'macos' : 'linux',
			[String(port), path.join(appDir, 'fixture.txt'), path.join(fakeSsh, 'secret_key'), fakeRealHome],
			{ PATH: process.env.PATH || '/usr/bin:/bin', HOME: caseHome },
			caseHome,
			{ realHome: fakeRealHome, appDir },
		);
		assert.equal(res.rc, 0, `rc=${res.rc} stderr=${res.err}`);
		const parsed = JSON.parse(res.out);
		assert.equal(parsed.fixture, 'app-fixture-ok');
		assert.match(parsed.net, /^BLOCKED:/);
		if (process.platform === 'darwin') {
			assert.match(parsed.ssh, /^BLOCKED:/);
			assert.match(parsed.home_write, /^BLOCKED:/);
		}
	} finally {
		srv.close();
		fs.rmSync(tmp, { recursive: true, force: true });
	}
});
