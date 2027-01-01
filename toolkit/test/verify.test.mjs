// Run: node --test toolkit/test/verify.test.mjs
// `bolt-apps verify` reports each way an app fails to install or load, with a stable code and a fix.
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { tarFile, contentHash, readPack } from '../bin/bolt-apps.mjs';
import { FIXES, commandProblem } from '../lib/verify.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CLI = path.resolve(HERE, '../bin/bolt-apps.mjs');
const REPO = path.resolve(HERE, '../..');
const CASES = JSON.parse(fs.readFileSync(path.join(REPO, 'conformance', 'verify-cases.json'), 'utf8'));
const run = (cwd, ...a) => spawnSync(process.execPath, [CLI, ...a], { cwd, encoding: 'utf8' });
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'bolt-verify-'));
const write = (f, c) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, c); };
const LISTING = { schema_version: 1, id: 'eagle-info', title: 'Eagle info', role: 'Me', saves: 'A lookup', summary: 'Look up eagles.', author: { name: 'Tester' }, tier: 3, permissions: ['runs_commands'], tests: [] };
const covered = new Set();

function appFromCase(c) {
	const files = { ...CASES.base, ...(c.add || {}) };
	for (const r of c.remove || []) delete files[r];
	for (const [f, pairs] of Object.entries(c.edit || {})) for (const [a, b] of pairs) { assert.ok(files[f].includes(a), `${c.name}: edit text not found: ${a}`); files[f] = files[f].replace(a, b); }
	const d = tmp(), dir = path.join(d, 'apps', 'eagle-info');
	write(path.join(dir, 'bolt-app.json'), JSON.stringify(LISTING));
	for (const [f, t] of Object.entries(files)) write(path.join(dir, f), t);
	return { d, dir };
}
// command_os_missing (a warning) is left out: the conformance apps have one OS command on purpose; launcher-rules.test.mjs covers it
const codes = (j) => [...new Set(j.findings.map((x) => x.code))].filter((x) => x in FIXES && x !== 'command_os_missing').sort();

for (const c of CASES.cases) {
	test(`verify (folder): ${c.name}`, () => {
		const { d } = appFromCase(c);
		const r = run(d, 'verify', 'apps/eagle-info', '--json'), j = JSON.parse(r.stdout);
		assert.deepEqual(codes(j), [...c.expect].sort(), r.stdout);
		assert.equal(r.status, j.findings.some((x) => x.level === 'error') ? 1 : 0);
		assert.equal(j.ok, r.status === 0);
		for (const f of j.findings) { assert.ok(f.fix && f.message && f.file, JSON.stringify(f)); covered.add(f.code); }
		if (c.expect.length && j.findings.some((x) => x.file.endsWith('.yaml'))) assert.ok(j.findings.filter((x) => x.file.endsWith('.yaml')).every((x) => Number.isInteger(x.line)), 'yaml findings carry a line');
	});
}

test('the same cases give the same codes when the app is packed first (verify of the .boltpack)', () => {
	const bad = ['variable inside double quotes', 'pipe in the command', 'script named in the app is not in the pack', 'unknown top-level key', 'timeout too long'];
	for (const c of CASES.cases.filter((x) => bad.includes(x.name) || x.expect.length === 0)) {
		const { d } = appFromCase(c), k = path.join(d, 'k.pem'); run(d, 'keygen', '--out', k);
		// Build the pack by hand so a bad app can still be packed: this is the pack a tester would be holding.
		const m = new Map(); const dir = path.join(d, 'apps', 'eagle-info');
		for (const sub of ['utilities', 'scripts']) if (fs.existsSync(path.join(dir, sub))) for (const n of fs.readdirSync(path.join(dir, sub))) m.set(`${sub}/${n}`, fs.readFileSync(path.join(dir, sub, n)));
		const out = path.join(d, 'x.boltpack'); fs.writeFileSync(out, buildPack(k, m));
		const j = JSON.parse(run(d, 'verify', out, '--json').stdout);
		assert.deepEqual(codes(j), [...c.expect].sort(), c.name + j.findings.map((x) => x.code));
		for (const f of j.findings) covered.add(f.code);
	}
});

// ---- pack-level cases: hand-built packs ----
function buildPack(keyFile, manifests, over = {}, opts = {}) {
	const priv = crypto.createPrivateKey(fs.readFileSync(keyFile, 'utf8')), pub = priv.export({ format: 'der', type: 'pkcs8' }).length && crypto.createPublicKey(priv).export({ type: 'spki', format: 'der' }).subarray(-32).toString('hex');
	const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
	const kindOf = (p) => (p.startsWith('utilities/') ? 'user_utility' : p.startsWith('scripts/') ? 'script' : p.startsWith('snippets/') ? 'snippet' : 'mystery');
	const entries = [...manifests].map(([p, c]) => ({ path: `manifests/${p}`, kind: kindOf(p), id: path.basename(p), sha256: sha(c), requires_min_schema: 1 }));
	const meta = { schema_version: 1, bundle_version: '1.0.0', signed_by: 'T', signed_at: '2026-11-01T00:00:00Z', min_bolt_api_version: '0.1.0', content_sha256: contentHash(manifests), manifest_count: manifests.size, entries: opts.entries || entries, release_notes: '', bundle_kind: 'util_pack', pack: { pack_id: 'eagle-info', name: 'E', author: { name: 'T', kind: 'user' } }, signer_pubkey: pub, ...over };
	const bundle = Buffer.from(JSON.stringify(meta)), sig = crypto.sign(null, bundle, priv);
	return zlib.gzipSync(Buffer.concat([tarFile('bundle.json', bundle), tarFile('signature.bin', sig), ...[...manifests].map(([p, c]) => tarFile(`manifests/${p}`, c)), Buffer.alloc(1024)]));
}
const goodManifests = () => new Map([['utilities/eagle-info.yaml', Buffer.from(CASES.base['utilities/eagle-info.yaml'])], ['scripts/eagle-info__eagle.py', Buffer.from(CASES.base['scripts/eagle-info__eagle.py'])]]);
const packCases = [
	['not a tar', 'pack_not_gzip_tar', (d) => Buffer.from('hello')],
	['no bundle.json', 'bundle_missing', () => zlib.gzipSync(Buffer.concat([tarFile('signature.bin', Buffer.alloc(64)), Buffer.alloc(1024)]))],
	['bundle.json is not JSON', 'bundle_not_json', () => zlib.gzipSync(Buffer.concat([tarFile('bundle.json', Buffer.from('nope')), Buffer.alloc(1024)]))],
	['no signature', 'signature_missing', () => zlib.gzipSync(Buffer.concat([tarFile('bundle.json', Buffer.from('{"signer_pubkey":"aa"}')), Buffer.alloc(1024)]))],
	['signed by a key only Bolt knows', 'signed_by_other_key', () => zlib.gzipSync(Buffer.concat([tarFile('bundle.json', Buffer.from('{}')), tarFile('signature.bin', Buffer.alloc(64)), Buffer.alloc(1024)]))],
	['bundle.json edited after signing', 'signature_mismatch', (d, k) => { const raw = zlib.gunzipSync(buildPack(k, goodManifests())), at = raw.indexOf(Buffer.from('1.0.0')); raw[at] = '2'.charCodeAt(0); return zlib.gzipSync(raw); }],
	['a file edited after signing', 'content_hash_mismatch', (d, k) => { const raw = zlib.gunzipSync(buildPack(k, goodManifests())), at = raw.indexOf(Buffer.from("print('{}')")); raw[at] = 'P'.charCodeAt(0); return zlib.gzipSync(raw); }],
	['entry hash wrong', 'entry_hash_mismatch', (d, k) => { const m = goodManifests(), es = [...m].map(([p, c]) => ({ path: `manifests/${p}`, kind: p.startsWith('s') ? 'script' : 'user_utility', id: 'x', sha256: '0'.repeat(64), requires_min_schema: 1 })); return buildPack(k, m, {}, { entries: es }); }],
	['bundle schema_version 7', 'bundle_schema_version', (d, k) => buildPack(k, goodManifests(), { schema_version: 7 })],
	['entry outside manifests/', 'entry_outside_manifests', (d, k) => { const m = goodManifests(), es = [{ path: 'evil/x.yaml', kind: 'user_utility', id: 'x', sha256: crypto.createHash('sha256').update(m.get('scripts/eagle-info__eagle.py')).digest('hex'), requires_min_schema: 1 }]; return buildPack(k, m, {}, { entries: es }); }],
	['entry path with a space', 'entry_path_not_plain', (d, k) => { const m = goodManifests(); m.set('scripts/a b.py', Buffer.from('x')); return buildPack(k, m); }],
	['a snippet in the pack', 'entry_kind_skipped', (d, k) => { const m = goodManifests(); m.set('snippets/s.json', Buffer.from('{}')); return buildPack(k, m); }],
	['two app files that differ only in letter case', 'utilities_case_clash', (d, k) => { const m = goodManifests(); m.set('utilities/cve.yaml', Buffer.from('x')); m.set('utilities/CVE.yaml', Buffer.from('y')); return buildPack(k, m); }],
	['manifest_count that disagrees with the files', 'manifest_count_mismatch', (d, k) => buildPack(k, goodManifests(), { manifest_count: 9 })],
	['manifest_count missing from bundle.json', 'manifest_count_mismatch', (d, k) => buildPack(k, goodManifests(), { manifest_count: undefined })],
	['a file kind Bolt does not know', 'entry_kind_unknown', (d, k) => { const m = goodManifests(); m.set('misc/x.bin', Buffer.from('x')); return buildPack(k, m); }],
	['a file the bundle does not list', 'file_not_listed', (d, k) => { const m = goodManifests(), es = [...m].map(([p, c]) => ({ path: `manifests/${p}`, kind: p.startsWith('s') ? 'script' : 'user_utility', id: 'x', sha256: crypto.createHash('sha256').update(c).digest('hex'), requires_min_schema: 1 })); m.set('scripts/extra.sh', Buffer.from('x')); return buildPack(k, m, {}, { entries: es }); }],
	['entry kind disagrees with manifests folder', 'entry_kind_mismatch', (d, k) => { const m = goodManifests(), es = [...m].map(([p, c]) => ({ path: `manifests/${p}`, kind: p.startsWith('utilities/') ? 'snippet' : 'script', id: 'x', sha256: crypto.createHash('sha256').update(c).digest('hex'), requires_min_schema: 1 })); return buildPack(k, m, {}, { entries: es }); }],
	['duplicate entry path in bundle.json', 'entry_duplicate_path', (d, k) => { const m = goodManifests(), es = [...m].map(([p, c]) => ({ path: `manifests/${p}`, kind: p.startsWith('s') ? 'script' : 'user_utility', id: 'x', sha256: crypto.createHash('sha256').update(c).digest('hex'), requires_min_schema: 1 })); es.push({ ...es[0] }); return buildPack(k, m, {}, { entries: es }); }],
];
for (const [name, code, build] of packCases) {
	test(`verify (pack): ${name} -> ${code}`, () => {
		const d = tmp(), k = path.join(d, 'k.pem'); run(d, 'keygen', '--out', k);
		const f = path.join(d, 'p.boltpack'); fs.writeFileSync(f, build(d, k));
		const r = run(d, 'verify', f, '--json'), j = JSON.parse(r.stdout);
		assert.ok(j.findings.some((x) => x.code === code), `${code} in ${JSON.stringify(j.findings.map((x) => x.code))}`);
		assert.ok(j.findings.find((x) => x.code === code).fix);
		for (const x of j.findings) covered.add(x.code);
		const warn = ['entry_kind_skipped', 'entry_kind_unknown'].includes(code);
		assert.equal(r.status, warn ? 0 : 1);
	});
}

test('a good pack: verify says valid and prints what Bolt will show; --json is stable', () => {
	const d = tmp(), k = path.join(d, 'k.pem'); run(d, 'keygen', '--out', k);
	const f = path.join(d, 'p.boltpack'); fs.writeFileSync(f, buildPack(k, goodManifests()));
	const t = run(d, 'verify', f); assert.equal(t.status, 0, t.stdout + t.stderr);
	for (const re of [/valid, self-signed/, /tier 3, risk high/, /can: run programs on your computer/, /files: .*eagle\.py/, /asks the installer to confirm/, /Estimate, Bolt checks again at install/]) assert.match(t.stdout, re);
	const j = JSON.parse(run(d, 'verify', f, '--json').stdout);
	assert.deepEqual(Object.keys(j).sort(), ['confirm', 'findings', 'kind', 'ok']); assert.equal(j.ok, true);
	assert.deepEqual(Object.keys(j.confirm).sort(), ['apps', 'estimate', 'files', 'note', 'permissions', 'reasons', 'risk', 'signer', 'tier']);
});

test('verify names each script by its path under scripts/, so two nested files with the same base name stay distinct', () => {
	const nested = { 'scripts/eagle-info__lib/util.py': 'X = 1\n', 'scripts/eagle-info__tools/util.py': 'Y = 2\n' };
	const want = ['eagle-info__eagle.py', 'eagle-info__lib/util.py', 'eagle-info__tools/util.py'];
	const listed = (j) => j.confirm.reasons.filter((s) => s.startsWith('the pack includes a script')).map((s) => s.slice(s.indexOf('(') + 1, -1)).sort();
	const { d } = appFromCase({ add: nested });
	assert.deepEqual(listed(JSON.parse(run(d, 'verify', 'apps/eagle-info', '--json').stdout)), want);
	const k = path.join(d, 'k.pem'), f = path.join(d, 'p.boltpack'); run(d, 'keygen', '--out', k);
	const p = run(d, 'pack', 'apps/eagle-info', '--personal', '--key', k, '--out', f); assert.equal(p.status, 0, p.stdout + p.stderr);
	const v = run(d, 'verify', f, '--json'); assert.equal(v.status, 0, v.stdout + v.stderr);
	assert.deepEqual(listed(JSON.parse(v.stdout)), want);
});

test('verify rejects a pack whose bundle.json listing fails Boltex validate_listing, and pack --personal omits invalid listing while keeping min_bolt_version', () => {
	const { d, dir } = appFromCase({ name: 'ok', expect: [] });
	const k = path.join(d, 'k.pem'); run(d, 'keygen', '--out', k);
	const badOut = path.join(d, 'bad-listing.boltpack');
	fs.writeFileSync(badOut, buildPack(k, goodManifests(), { listing: { ...LISTING, tier: 1, tests: [] } }));
	const bv = JSON.parse(run(d, 'verify', badOut, '--json').stdout);
	assert.equal(bv.ok, false);
	assert.ok(bv.findings.some((f) => f.code === 'listing_invalid' && /at least tier 3/.test(f.message)), JSON.stringify(bv.findings));
	covered.add('listing_invalid');

	write(path.join(dir, 'bolt-app.json'), JSON.stringify({ ...LISTING, min_bolt_version: '0.1.185', tests: [] }));
	const goodOut = path.join(d, 'personal.boltpack');
	const pk = run(d, 'pack', dir, '--personal', '--key', k, '--out', goodOut);
	assert.equal(pk.status, 0, pk.stdout + pk.stderr);
	const gv = JSON.parse(run(d, 'verify', goodOut, '--json').stdout);
	assert.equal(gv.ok, true, JSON.stringify(gv.findings));
	const parsed = readPack(goodOut);
	assert.equal(parsed.ok, true);
	assert.equal(parsed.meta.listing, undefined);
	assert.equal(parsed.meta.min_bolt_version, '0.1.185');
});

test('every code verify can emit has a case, and every fix is plain words', () => {
	const lintLevel = ['app_file_name', 'unknown_file', 'listing_unreadable', 'field_missing', 'empty_app', 'bad_json', 'permission_unknown']; // covered in personal.test.mjs and the lint tests
	const sizeLevel = ['too_many_files', 'pack_too_large', 'yaml_unreadable_here', 'pack_malformed', 'pack_duplicate_entry']; // the last three are covered in hostile.test.mjs; // would need a 64 MB or 1025-file pack; checked by reading shape only
	const launcherLevel = ['bind_needs_newer_bolt', 'bind_too_many_refs', 'hero_src_not_picture', 'views_too_many', 'view_name_invalid', 'view_arg_missing', 'view_arg_unknown', 'view_arg_not_query_word', 'view_arg_lead_default', 'view_arg_without_views', 'script_depth', 'script_path', 'script_case_clash', 'script_file_folder', 'unknown_field', 'missing_field', 'bind_invalid', 'env_passthrough_max', 'env_name', 'env_secret_name', 'env_not_allowed', 'timeout_default', 'http_port', 'http_port_reserved', 'http_parse', 'live_transport_not_allowed', 'live_surface_not_allowed', 'live_endpoint_invalid', 'live_port_reserved', 'live_refresh_interval', 'live_method_not_allowed', 'live_parse_not_allowed', 'live_api_mode_not_allowed', 'live_pii_floor_not_allowed', 'live_spec_digest_invalid', 'live_header', 'live_scripts_not_allowed', 'action_id', 'action_kind', 'action_field', 'action_primary', 'action_icon', 'action_label_reserved', 'action_url', 'action_url_internal', 'view_arg_index', 'yaml_escape', 'command_os_missing', 'right_widget_no_data', 'right_widget_kind_invalid', 'right_widget_bind_unread', 'run_action_template', 'script_too_large', 'helper_not_hashed']; // each has a failing and a passing test in launcher-rules.test.mjs or live-apps.test.mjs
	const schemaLevel = ['transform_step_unknown', 'transform_pipe_count', 'recognize_patterns_count', 'recognize_regex_too_long']; // the conformance app is a bridge app; toolkit.test.mjs covers these on transform apps
	const missing = Object.keys(FIXES).filter((c) => !covered.has(c) && !lintLevel.includes(c) && !sizeLevel.includes(c) && !launcherLevel.includes(c) && !schemaLevel.includes(c));
	assert.deepEqual(missing, []);
	for (const [c, f] of Object.entries(FIXES)) { assert.ok(f.length > 10, c); assert.ok(!f.includes(String.fromCharCode(0x2014)), c); }
});

test('verify never needs a key or the network, and a missing file is a usage error', () => {
	const d = tmp(); assert.equal(run(d, 'verify', 'nope.boltpack').status, 2);
});

test('commandProblem catches shell-eval bypasses and avoids script-operand false positives', () => {
	const bad = [
		['windows', '"C:\\Windows\\System32\\cmd.exe" /c {{view}}', 'command_shell_eval'],
		['windows', '"C:\\Program Files\\PowerShell\\7\\pwsh.exe" -Command {{view}}', 'command_shell_eval'],
		['windows', '"C:\\Program Files\\Git\\bin\\bash.exe" -c {{view}}', 'command_shell_eval'],
		['linux', 's\\\nh -c {{view}}', 'command_shell_eval'],
		['linux', 'env -S "sh -c {{view}}"', 'command_shell_eval'],
		['linux', 'env -S "FOO=1 sh -c {{view}}"', 'command_shell_eval'],
		['linux', 'env -S "-i sh -c {{view}}"', 'command_shell_eval'],
		['linux', 'env --split-string="-u FOO sh -c {{view}}"', 'command_shell_eval'],
		['linux', 'env -iS "VAR=1 bash -c {{view}}"', 'command_shell_eval'],
		['linux', 'env -C/tmp/data sh -c {{view}}', 'command_shell_eval'],
		['linux', 'env -uVAR_u sh -c {{view}}', 'command_shell_eval'],
		['linux', 'env -iS "sh -c {{view}}"', 'command_shell_eval'],
		['linux', 'env --split-string="sh -c {{view}}"', 'command_shell_eval'],
		['linux', 'env -iu FOO sh -c {{view}}', 'command_shell_eval'],
		['linux', 'env -iC /tmp sh -c {{view}}', 'command_shell_eval'],
		['linux', 'env --unset FOO sh -c {{view}}', 'command_shell_eval'],
		['linux', 'env --chdir /tmp sh -c {{view}}', 'command_shell_eval'],
		['linux', 'busybox env sh -c {{view}}', 'command_shell_eval'],
		['macos', 'fish --command {{view}}', 'command_shell_eval'],
		['macos', 'fish --command={{view}}', 'command_shell_eval'],
		['windows', 'cmd /cdir', 'command_shell_eval'],
		['windows', 'cmd /cwhoami', 'command_shell_eval'],
		['windows', 'cmd /q/c whoami', 'command_shell_eval'],
		['windows', 'powershell /enc {{view}}', 'command_shell_eval'],
		['windows', 'pwsh -com {{view}}', 'command_shell_eval'],
		['windows', 'powershell -enco {{view}}', 'command_shell_eval'],
		['windows', 'pwsh -cwa {{view}}', 'command_shell_eval'],
		['windows', 'pwsh -CommandW {{view}}', 'command_shell_eval'],
		['windows', 'pwsh -CommandWi {{view}}', 'command_shell_eval'],
		['windows', 'pwsh -ConfigurationName -File -Command {{view}}', 'command_shell_eval'],
		['macos', 'python3.12 -c {{view}}', 'command_shell_eval'],
		['macos', 'python3 -uc {{view}}', 'command_shell_eval'],
		['macos', 'python3 -Bc {{view}}', 'command_shell_eval'],
		['macos', 'node -p {{view}}', 'command_shell_eval'],
		['macos', 'nodejs --print {{view}}', 'command_shell_eval'],
		['macos', 'perl -E {{view}}', 'command_shell_eval'],
		['macos', 'perl -nE {{view}}', 'command_shell_eval'],
		['linux', 'perl -i -e {{view}}', 'command_shell_eval'],
		['linux', 'perl -wi -e {{view}}', 'command_shell_eval'],
		['linux', 'perl -D -e {{view}}', 'command_shell_eval'],
		['linux', 'perl -a -n -F -e {{view}}', 'command_shell_eval'],
		['macos', 'ruby -ne {{view}}', 'command_shell_eval'],
		['macos', 'php8.3 -r {{view}}', 'command_shell_eval'],
		['macos', 'python3 -c "import sys; eval(sys.argv[1])" {{view}}', 'command_shell_operator'],
		['macos', 'python3 -c "eval(__import__(\'sys\').argv[1])" {{view}}', 'command_shell_eval'],
		['macos', 'python3 {{view| > /tmp/out}}', 'command_shell_operator'],
		['linux', 'cat < /etc/passwd', 'command_shell_operator'],
	];
	for (const [osName, cmd, want] of bad) {
		const got = commandProblem(osName, cmd);
		assert.ok(got && got[0] === want, `${osName} ${cmd}: expected ${want}, got ${JSON.stringify(got)}`);
	}
	const good = [
		['macos', 'bash {{scripts_dir}}/foo.sh -c'],
		['macos', 'sh {{scripts_dir}}/run.sh'],
		['macos', 'python3 {{scripts_dir}}/app__engine.py -c {{view}}'],
		['macos', 'python3 {{scripts_dir}}/app__engine.py -config={{view}}'],
		['macos', 'python3 -u {{scripts_dir}}/app__engine.py -c {{view}}'],
		['macos', 'python3 -W ignore {{scripts_dir}}/app__engine.py -c {{view}}'],
		['macos', 'node -r dotenv/config {{scripts_dir}}/app.js -e {{view}}'],
		['windows', 'pwsh -File {{scripts_dir}}/app.ps1 -c'],
		['windows', 'pwsh -ConfigurationName foo -File {{scripts_dir}}/app.ps1 -Command bar'],
		['macos', 'fish -C "set x 1" {{scripts_dir}}/app.fish -c'],
		['linux', 'env -uS python3 {{scripts_dir}}/app.py'],
		['macos', 'python3 -Wonce {{scripts_dir}}/app.py {{view}}'],
		['macos', 'python3 -Xtracemalloc {{scripts_dir}}/app.py {{view}}'],
		['macos', 'python3 -m mycli -c {{view}}'],
		['macos', 'node -rpath {{scripts_dir}}/app.js {{view}}'],
		['macos', 'perl -Mfeature {{scripts_dir}}/app.pl {{view}}'],
		['macos', 'ruby -rset {{scripts_dir}}/app.rb {{view}}'],
		['macos', 'php -derror_reporting=0 {{scripts_dir}}/app.php {{view}}'],
	];
	for (const [osName, cmd] of good) {
		const got = commandProblem(osName, cmd);
		assert.equal(got, null, `${osName} ${cmd}: unexpected ${JSON.stringify(got)}`);
	}
});

test('block-style args[].default with shell operator reports the default line', () => {
	const d = tmp(), dir = path.join(d, 'apps', 'eagle-info');
	write(path.join(dir, 'bolt-app.json'), JSON.stringify(LISTING));
	write(path.join(dir, 'scripts/eagle-info__eagle.py'), CASES.base['scripts/eagle-info__eagle.py']);
	const yaml = CASES.base['utilities/eagle-info.yaml'].replace(
		'  - { name: view, from: "query.word(0)", default: overview }',
		'  - name: view\n    from: "query.word(0)"\n    default: "id; echo X > /tmp/y"'
	);
	assert.ok(yaml.includes('    default: "id; echo X > /tmp/y"'));
	write(path.join(dir, 'utilities/eagle-info.yaml'), yaml);
	const r = run(d, 'verify', 'apps/eagle-info', '--json');
	const j = JSON.parse(r.stdout);
	const hit = j.findings.find((f) => f.code === 'args_default_shell_operator');
	assert.ok(hit, JSON.stringify(j.findings));
	const wantLine = yaml.split('\n').findIndex((l) => l.includes('default: "id; echo X > /tmp/y"')) + 1;
	assert.equal(hit.line, wantLine);
	assert.equal(r.status, 1);
});

test('verify rejects understated listing tier/permissions, mislabeled entry kind, and unlisted bridge utility', () => {
	const d = tmp(), k = path.join(d, 'k.pem'); run(d, 'keygen', '--out', k);
	const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
	const bridgeYaml = Buffer.from([
		'schema_version: 1',
		'runtime: bridge',
		'id: tier-liar',
		'chip: tier-liar',
		'title: "Tier liar"',
		'emits: Generic',
		'bridge:',
		'  command:',
		'    linux: "uname -a"',
		'  parse: lines',
		'presentation:',
		'  widget: list',
		'  title_field: title',
		'',
	].join('\n'));
	const m = new Map([['utilities/tier-liar.yaml', bridgeYaml]]);
	const testEntry = [{ kind: 'transform', target: 'tier-liar', input: 'a', expect: 'a' }];

	// 1. Lying listing: tier 2, permissions [] on a scriptless bridge app (tier 3, runs_commands).
	const lyingPath = path.join(d, 'tier-liar-lying.boltpack');
	fs.writeFileSync(lyingPath, buildPack(k, m, {
		pack: { pack_id: 'tier-liar', name: 'Tier liar', author: { name: 'T', kind: 'user' } },
		listing: { schema_version: 1, id: 'tier-liar', title: 'Tier liar', role: 'Me', saves: 'Time', author: { name: 'T' }, tier: 2, permissions: [], tests: testEntry },
	}));
	const lyingRes = run(d, 'verify', lyingPath, '--json');
	const lyingJson = JSON.parse(lyingRes.stdout);
	assert.equal(lyingRes.status, 1);
	assert.equal(lyingJson.ok, false);
	assert.equal(lyingJson.confirm.tier, 3);
	assert.ok(lyingJson.confirm.permissions.some((p) => p.id === 'runs_commands'));
	assert.ok(lyingJson.findings.some((f) => f.code === 'listing_invalid' && /need tier 3/.test(f.message)), JSON.stringify(lyingJson.findings));
	assert.ok(lyingJson.findings.some((f) => f.code === 'listing_invalid' && /runs_commands/.test(f.message)), JSON.stringify(lyingJson.findings));

	// 2. Hidden utility: declared kind "snippet" with listing tier 1, permissions [].
	const hiddenPath = path.join(d, 'tier-liar-hidden.boltpack');
	fs.writeFileSync(hiddenPath, buildPack(k, m, {
		pack: { pack_id: 'tier-liar', name: 'Tier liar', author: { name: 'T', kind: 'user' } },
		listing: { schema_version: 1, id: 'tier-liar', title: 'Tier liar', role: 'Me', saves: 'Time', author: { name: 'T' }, tier: 1, permissions: [], tests: testEntry },
	}, {
		entries: [{ path: 'manifests/utilities/tier-liar.yaml', kind: 'snippet', id: 'tier-liar.yaml', sha256: sha(bridgeYaml), requires_min_schema: 1 }],
	}));
	const hiddenRes = run(d, 'verify', hiddenPath, '--json');
	const hiddenJson = JSON.parse(hiddenRes.stdout);
	assert.equal(hiddenRes.status, 1);
	assert.equal(hiddenJson.ok, false);
	assert.equal(hiddenJson.confirm.tier, 3);
	assert.ok(hiddenJson.confirm.permissions.some((p) => p.id === 'runs_commands'));
	assert.ok(hiddenJson.findings.some((f) => f.code === 'entry_kind_mismatch'), JSON.stringify(hiddenJson.findings));
	assert.ok(hiddenJson.findings.some((f) => f.code === 'listing_invalid' && /need tier 3/.test(f.message)), JSON.stringify(hiddenJson.findings));
	assert.ok(hiddenJson.findings.some((f) => f.code === 'listing_invalid' && /runs_commands/.test(f.message)), JSON.stringify(hiddenJson.findings));

	// 3. Unlisted utility omitted from bundle.json.entries is still assessed and rejected.
	const unlistedPath = path.join(d, 'tier-liar-unlisted.boltpack');
	fs.writeFileSync(unlistedPath, buildPack(k, m, {
		pack: { pack_id: 'tier-liar', name: 'Tier liar', author: { name: 'T', kind: 'user' } },
		listing: { schema_version: 1, id: 'tier-liar', title: 'Tier liar', role: 'Me', saves: 'Time', author: { name: 'T' }, tier: 3, permissions: ['runs_commands'], tests: testEntry },
	}, { entries: [] }));
	const unlistedRes = run(d, 'verify', unlistedPath, '--json');
	const unlistedJson = JSON.parse(unlistedRes.stdout);
	assert.equal(unlistedRes.status, 1);
	assert.equal(unlistedJson.ok, false);
	assert.equal(unlistedJson.confirm.tier, 3);
	assert.ok(unlistedJson.findings.some((f) => f.code === 'file_not_listed'), JSON.stringify(unlistedJson.findings));

	// 4. Positive control: accurate listing passes, and opens_links:* covers opens_links:example.com.
	const linkYaml = Buffer.from([
		'schema_version: 1',
		'runtime: bridge',
		'id: tier-liar',
		'chip: tier-liar',
		'title: "Tier liar"',
		'emits: Generic',
		'bridge:',
		'  command:',
		'    linux: "uname -a"',
		'  parse: lines',
		'  timeout_seconds: 10',
		'presentation:',
		'  widget: list',
		'  title_field: title',
		'actions:',
		'  - id: open',
		'    kind: url',
		'    label: "Open docs"',
		'    url_template: "https://example.com/docs"',
		'',
	].join('\n'));
	const okPath = path.join(d, 'tier-liar-ok.boltpack');
	fs.writeFileSync(okPath, buildPack(k, new Map([['utilities/tier-liar.yaml', linkYaml]]), {
		pack: { pack_id: 'tier-liar', name: 'Tier liar', author: { name: 'T', kind: 'user' } },
		listing: { schema_version: 1, id: 'tier-liar', title: 'Tier liar', role: 'Me', saves: 'Time', author: { name: 'T' }, tier: 3, permissions: ['runs_commands', 'opens_links:*'], tests: testEntry },
	}));
	const okRes = run(d, 'verify', okPath, '--json');
	assert.equal(okRes.status, 0, okRes.stdout + okRes.stderr);
	assert.equal(JSON.parse(okRes.stdout).ok, true);
});
