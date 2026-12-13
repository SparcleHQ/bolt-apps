// Run: node --test toolkit/test/live-apps.test.mjs
// Tests for runtime: live schema rules, runtime validation parity, and the 7 live starter packs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { assessYaml, isDeclarativeLiveGalleryEligible, plainPermission, listingPermissions } from '../lib/assess.mjs';
import { liveProblems } from '../lib/boltrules.mjs';
import { checkManifests } from '../lib/verify.mjs';
import { parseYaml } from '../lib/yamlsubset.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '../..');
const CLI = path.resolve(HERE, '../bin/bolt-apps.mjs');
const run = (cwd, ...a) => spawnSync(process.execPath, [CLI, ...a], { cwd, encoding: 'utf8' });
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'bolt-live-'));
const write = (f, c) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, c); };

const LIVE_STARTERS = ['acp-agent-live', 'openclaw-live', 'hermes-live', 'nemoclaw-nim', 'ollama-live', 'live-metrics-http', 'live-pulse-ws'];

const liveYaml = (liveLines, extra = '') => [
	'schema_version: 2',
	'runtime: live',
	'id: demo-live',
	'chip: demo-live',
	'title: "Demo Live"',
	'emits: Generic',
	'live:',
	...liveLines.map((l) => `  ${l}`),
	'presentation:',
	'  widget: list',
	'  title_field: title',
	...(extra ? [extra] : []),
].join('\n') + '\n';

const codes = (y) => assessYaml(y, 'demo-live', { pack: true }).problems.map((p) => p.code);

test('schema/user-app.schema.json: description includes live and allOf forbids live on transform, http_local, and bridge', () => {
	const sc = JSON.parse(fs.readFileSync(path.join(REPO, 'schema/user-app.schema.json'), 'utf8'));
	assert.match(sc.description, /\blive\b/);
	for (const rt of ['transform', 'http_local', 'bridge']) {
		const rule = sc.allOf.find((x) => x.if?.properties?.runtime?.const === rt);
		assert.ok(rule, `allOf rule for ${rt}`);
		const notReqs = (rule.then?.not?.anyOf || []).flatMap((x) => x.required || []);
		assert.ok(notReqs.includes('live'), `runtime: ${rt} must forbid live in schema allOf`);
	}
	// verify/assess also forbid live on transform, http_local, and bridge
	for (const [rt, block] of [
		['transform', 'transform:\n  pipe: [trim]'],
		['http_local', 'http:\n  port: 8080\n  request: { path: /x }\n  parse: json\n  timeout_seconds: 5'],
		['bridge', 'bridge:\n  command:\n    macos: "python3 {{scripts_dir}}/demo__run.py"\n  parse: json\n  timeout_seconds: 10'],
	]) {
		const yaml = `schema_version: 2\nruntime: ${rt}\nid: demo\nchip: demo\ntitle: Demo\nemits: Generic\n${block}\nlive:\n  transport: http\n  endpoint: https://example.com/api\n  surface: dashboard\npresentation:\n  widget: list\n`;
		const res = checkManifests([{ path: 'utilities/demo.yaml', kind: 'user_utility', content: Buffer.from(yaml) }]);
		assert.ok(res.findings.some((f) => f.code === 'block_not_allowed'), `verify must reject live: on ${rt}`);
	}
});

test('live endpoint schemes: acp and ws allow wss:// or loopback ws://; http and sse allow https:// or loopback http://', () => {
	assert.deepEqual(codes(liveYaml(['transport: acp', 'endpoint: ws://127.0.0.1:18643/acp', 'surface: chat'])), []);
	assert.deepEqual(codes(liveYaml(['transport: acp', 'endpoint: ws://localhost:18643/acp', 'surface: chat'])), []);
	assert.deepEqual(codes(liveYaml(['transport: acp', 'endpoint: ws://[::1]:18643/acp', 'surface: chat'])), []);
	assert.deepEqual(codes(liveYaml(['transport: acp', 'endpoint: wss://agent.example.com/acp', 'surface: chat'])), []);
	assert.deepEqual(codes(liveYaml(['transport: ws', 'endpoint: ws://127.0.0.1:18789/rpc', 'surface: chat'])), []);
	assert.deepEqual(codes(liveYaml(['transport: ws', 'endpoint: wss://ws.example.com/rpc', 'surface: channel'])), []);
	assert.deepEqual(codes(liveYaml(['transport: http', 'endpoint: http://127.0.0.1:11434/api/tags', 'surface: dashboard'])), []);
	assert.deepEqual(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com/status', 'surface: card'])), []);
	assert.deepEqual(codes(liveYaml(['transport: sse', 'endpoint: http://127.0.0.1:18642/v1/chat/completions', 'surface: chat'])), []);
	assert.deepEqual(codes(liveYaml(['transport: sse', 'endpoint: https://integrate.api.nvidia.com/v1/chat/completions', 'surface: chat'])), []);

	// Mismatched schemes and non-loopback plaintext are rejected
	for (const [tr, ep] of [
		['acp', 'https://agent.example.com/acp'],
		['acp', 'http://127.0.0.1:18643/acp'],
		['acp', 'ws://agent.example.com/acp'],
		['ws', 'https://ws.example.com/rpc'],
		['ws', 'ws://ws.example.com/rpc'],
		['http', 'wss://api.example.com/status'],
		['http', 'http://api.example.com/status'],
		['sse', 'ws://127.0.0.1:18642/events'],
		['sse', 'http://api.example.com/events'],
	]) {
		assert.ok(codes(liveYaml([`transport: ${tr}`, `endpoint: ${ep}`, 'surface: chat'])).includes('live_endpoint_invalid'), `${tr} ${ep}`);
	}
});

test('live endpoint SSRF, metadata, private IP, embedded credentials, and Bolt reserved ports are refused', () => {
	const ip = (...octets) => octets.join('.');
	const internalHost = (...labels) => labels.join('.');
	const ssrfUrls = [
		`https://${ip(169, 254, 169, 254)}/latest/meta-data/`,
		`https://${internalHost('metadata', 'google', 'internal')}/computeMetadata/v1/`,
		'https://metadata.goog/v1/',
		`https://${ip(10, 0, 0, 1)}/api`,
		`https://${ip(172, 16, 0, 1)}/api`,
		`https://${ip(192, 168, 1, 10)}/api`,
		`https://${ip(100, 64, 0, 1)}/api`,
		'https://0.0.0.0/api',
		'https://[::]/api',
		'https://[fd00:ec2::254]/api',
		'https://[fe80::1]/api',
		'https://[::ffff:127.0.0.1]/api',
		'https://intranet/api',
		'https://user:pass@api.example.com/api',
	];
	for (const ep of ssrfUrls) {
		assert.ok(codes(liveYaml(['transport: http', `endpoint: ${ep}`, 'surface: dashboard'])).includes('live_endpoint_invalid'), ep);
	}
	for (const port of [13017, 13020, 13027, 15432, 15441]) {
		assert.ok(codes(liveYaml(['transport: acp', `endpoint: ws://127.0.0.1:${port}/acp`, 'surface: chat'])).includes('live_port_reserved'), String(port));
	}
});

test('live enums, refresh_interval_secs, and headers denylist match runtime rules', () => {
	assert.ok(codes(liveYaml(['transport: grpc', 'endpoint: https://api.example.com', 'surface: chat'])).includes('live_transport_not_allowed'));
	assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: modal'])).includes('live_surface_not_allowed'));
	assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'method: DELETE'])).includes('live_method_not_allowed'));
	assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'parse: xml'])).includes('live_parse_not_allowed'));
	assert.ok(codes(liveYaml(['transport: sse', 'endpoint: https://api.example.com', 'surface: chat', 'api_mode: graphql'])).includes('live_api_mode_not_allowed'));
	assert.ok(codes(liveYaml(['transport: sse', 'endpoint: https://api.example.com', 'surface: chat', 'pii_floor: none'])).includes('live_pii_floor_not_allowed'));
	assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'spec_digest: abc'])).includes('live_spec_digest_invalid'));
	assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'allowed_hosts: [other.example.com]'])).includes('live_endpoint_invalid'));

	assert.deepEqual(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'refresh_interval_secs: 5'])), []);
	assert.deepEqual(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'refresh_interval_secs: 3600'])), []);
	for (const bad of [4, 3601, 0, -1]) {
		assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', `refresh_interval_secs: ${bad}`])).includes('live_refresh_interval'), String(bad));
	}

	for (const hdr of ['Authorization', 'Cookie', 'Host', 'Connection', 'Transfer-Encoding', 'Upgrade', 'Proxy-Authorization', 'X-Api-Key', 'Keep-Alive']) {
		assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', `headers: { ${hdr}: val }`])).includes('live_header'), hdr);
	}
	assert.ok(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'headers: { X-Env: "${env:SECRET_TOKEN}" }'])).includes('live_header'));
	assert.deepEqual(codes(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard', 'headers: { X-Client: bolt, X-Region: "${env:AWS_REGION}" }'])), []);
	assert.deepEqual(liveProblems(parseYaml(liveYaml(['transport: http', 'endpoint: https://api.example.com', 'surface: dashboard']))), []);
});

test('assess.mjs mirrors pack validation: vault_grant, plainPermission, and listingPermissions', () => {
	const y = liveYaml(['transport: sse', 'endpoint: https://integrate.api.nvidia.com/v1/chat/completions', 'surface: chat', 'vault_item_hint: nvidia-nim-api-key']);
	const a = assessYaml(y, 'demo-live', { pack: true });
	assert.equal(a.tier, 3);
	assert.deepEqual(a.permissions, ['network:integrate.api.nvidia.com', 'vault_grant']);
	assert.ok(a.reasons.some((r) => r.includes('integrate.api.nvidia.com') && r.includes('sse')));
	assert.ok(a.reasons.some((r) => r.includes('nvidia-nim-api-key') && r.includes('Vault')));

	assert.equal(plainPermission('network:localhost:8080'), 'talk to a service on this computer (port 8080)');
	assert.equal(plainPermission('network:integrate.api.nvidia.com'), 'connect to integrate.api.nvidia.com over the network');
	assert.equal(plainPermission('vault_grant'), 'use a secret from Bolt Vault with an app-bound grant');
	assert.deepEqual(listingPermissions(['network:integrate.api.nvidia.com', 'vault_grant']), ['network', 'vault_grant']);
});

test('runtime: live packs cannot bundle scripts/* (lint, pack, verify folder, verify pack)', () => {
	const d = tmp(), dir = path.join(d, 'apps', 'demo-live');
	write(path.join(dir, 'bolt-app.json'), JSON.stringify({
		schema_version: 1, id: 'demo-live', title: 'Demo Live', role: 'Test', saves: 'Time',
		author: { name: 'Tester' }, tier: 3, permissions: ['network'], min_bolt_version: '0.1.186',
		tests: [{ kind: 'transform', name: 'declares app', target: 'demo-live', input: '', expect: '' }],
	}));
	write(path.join(dir, 'utilities', 'demo-live.yaml'), liveYaml(['transport: http', 'endpoint: http://127.0.0.1:18644/api/metrics', 'surface: dashboard']));
	write(path.join(dir, 'scripts', 'demo-live__extra.py'), 'print(1)\n');

	const l = run(d, 'lint', 'apps/demo-live', '--personal', '--json');
	assert.equal(l.status, 1);
	assert.ok(JSON.parse(l.stdout).reports[0].findings.some((f) => f.code === 'live_scripts_not_allowed'));

	const v = run(d, 'verify', 'apps/demo-live', '--json');
	assert.equal(v.status, 1);
	const vf = JSON.parse(v.stdout).findings.filter((f) => f.code === 'live_scripts_not_allowed');
	assert.equal(vf.length, 1);

	const k = path.join(d, 'k.pem'); run(d, 'keygen', '--out', k);
	const p = run(d, 'pack', 'apps/demo-live', '--personal', '--key', k);
	assert.equal(p.status, 1);
	assert.match(p.stderr, /live_scripts_not_allowed/);
});

test('all 7 live starter packs have min_bolt_version 0.1.186, valid non-empty tests, no scripts, and pass lint and verify cleanly', () => {
	const boltAppSchema = JSON.parse(fs.readFileSync(path.join(REPO, 'schema/bolt-app.schema.json'), 'utf8'));
	const permRe = new RegExp(boltAppSchema.properties.permissions.items.pattern);
	const validKinds = new Set(['snippet', 'search', 'transform', 'recognizer']);
	for (const id of LIVE_STARTERS) {
		const dir = path.join(REPO, 'kit/examples', id);
		assert.ok(!fs.existsSync(path.join(dir, 'scripts')), `${id} must not have scripts/`);
		const listing = JSON.parse(fs.readFileSync(path.join(dir, 'bolt-app.json'), 'utf8'));
		assert.equal(listing.min_bolt_version, '0.1.186', `${id} min_bolt_version`);
		assert.ok(Array.isArray(listing.tests) && listing.tests.length >= 1, `${id} tests minItems: 1`);
		for (const t of listing.tests) {
			assert.ok(validKinds.has(t.kind), `${id} test kind ${t.kind}`);
			assert.equal(typeof t.target, 'string');
			assert.equal(typeof t.input, 'string');
			assert.equal(typeof t.expect, 'string');
		}
		for (const p of listing.permissions) assert.ok(permRe.test(p), `${id} permission ${p}`);

		const l = run(REPO, 'lint', `kit/examples/${id}`, '--personal', '--json');
		assert.equal(l.status, 0, `${id} lint: ${l.stdout}${l.stderr}`);
		assert.deepEqual(JSON.parse(l.stdout).reports[0].findings, [], `${id} lint findings`);

		const v = run(REPO, 'verify', `kit/examples/${id}`, '--json');
		assert.equal(v.status, 0, `${id} verify: ${v.stdout}${v.stderr}`);
		const vj = JSON.parse(v.stdout);
		assert.deepEqual(vj.findings, [], `${id} verify findings`);
		if (id === 'nemoclaw-nim') {
			assert.ok(vj.confirm.permissions.some((p) => p.id === 'vault_grant'), 'nemoclaw-nim confirm includes vault_grant');
		}
	}
});

test('assessYaml sets declarativeLive only for zero-script non-loopback https/wss live apps with allowed_hosts and bounded actions', () => {
	const nimYaml = fs.readFileSync(path.join(REPO, 'kit/examples/nemoclaw-nim/utilities/nemoclaw-nim.yaml'), 'utf8');
	const nim = assessYaml(nimYaml, 'nemoclaw-nim', { pack: true });
	assert.equal(nim.tier, 3);
	assert.equal(nim.declarativeLive, true);
	assert.equal(isDeclarativeLiveGalleryEligible(nim), true);

	const pulseYaml = fs.readFileSync(path.join(REPO, 'kit/examples/live-pulse-ws/utilities/live-pulse-ws.yaml'), 'utf8');
	const pulse = assessYaml(pulseYaml, 'live-pulse-ws', { pack: true });
	assert.equal(pulse.tier, 3);
	assert.equal(pulse.declarativeLive, false);
	assert.equal(isDeclarativeLiveGalleryEligible(pulse), false);

	const badCases = [
		['missing allowed_hosts', liveYaml(['transport: sse', 'endpoint: https://api.example.com/v1', 'surface: chat'])],
		['empty allowed_hosts', liveYaml(['transport: sse', 'endpoint: https://api.example.com/v1', 'surface: chat', 'allowed_hosts: []'])],
		['mismatched allowed_hosts', liveYaml(['transport: sse', 'endpoint: https://api.example.com/v1', 'surface: chat', 'allowed_hosts: [other.example.com]'])],
		['loopback wss', liveYaml(['transport: ws', 'endpoint: wss://localhost:8443/ws', 'surface: chat', 'allowed_hosts: [localhost]'])],
		['detect block', liveYaml(['transport: http', 'endpoint: https://api.example.com/v1', 'surface: dashboard', 'allowed_hosts: [api.example.com]'], 'detect:\n  binary: curl')],
		['unbounded url action', liveYaml(['transport: http', 'endpoint: https://api.example.com/v1', 'surface: dashboard', 'allowed_hosts: [api.example.com]'], 'actions:\n  - { id: open, kind: url, label: Open, url_template: "{{link}}" }')],
		['run action', liveYaml(['transport: http', 'endpoint: https://api.example.com/v1', 'surface: dashboard', 'allowed_hosts: [api.example.com]'], 'actions:\n  - { id: go, kind: run, label: Go, query_template: refresh }')],
	];
	for (const [name, y] of badCases) {
		const a = assessYaml(y, 'demo-live', { pack: true });
		assert.equal(a.declarativeLive, false, name);
		assert.equal(isDeclarativeLiveGalleryEligible(a), false, name);
	}

	const boundedAction = assessYaml(
		liveYaml(
			['transport: http', 'endpoint: https://api.example.com/v1', 'surface: dashboard', 'allowed_hosts: [api.example.com]'],
			'actions:\n  - { id: open, kind: url, label: Docs, url_template: "https://docs.example.com/{{id}}" }',
		),
		'demo-live',
		{ pack: true },
	);
	assert.equal(boundedAction.declarativeLive, true);
	assert.equal(isDeclarativeLiveGalleryEligible(boundedAction), true);
});

test('--allow-live accepts zero-script declarative live apps and still rejects loopback, missing allowed_hosts, and script apps with tier3_not_accepted', () => {
	// Copy nemoclaw-nim into a clean temp app directory (without the loopback note in README.md).
	const d = tmp(), nimDir = path.join(d, 'apps', 'nemoclaw-nim');
	fs.cpSync(path.join(REPO, 'kit/examples/nemoclaw-nim'), nimDir, { recursive: true });
	write(path.join(nimDir, 'README.md'), '# nemoclaw-nim\n\nDeclarative HTTPS SSE app using Bolt Vault (`nvidia-nim-api-key`).\n');

	// Without --allow-live, gallery lint still rejects runtime: live with tier3_not_accepted.
	const noFlag = run(d, 'lint', 'apps/nemoclaw-nim', '--json');
	assert.equal(noFlag.status, 1);
	assert.ok(JSON.parse(noFlag.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));

	// With --allow-live, lint and pack succeed and verify passes cleanly.
	const okLint = run(d, 'lint', 'apps/nemoclaw-nim', '--allow-live', '--json');
	assert.equal(okLint.status, 0, okLint.stdout + okLint.stderr);
	assert.deepEqual(JSON.parse(okLint.stdout).reports[0].findings, []);

	const k = path.join(d, 'k.pem'), out = path.join(d, 'nemoclaw-nim.boltpack');
	assert.equal(run(d, 'keygen', '--out', k).status, 0);
	const okPack = run(d, 'pack', 'apps/nemoclaw-nim', '--allow-live', '--key', k, '--out', out);
	assert.equal(okPack.status, 0, okPack.stdout + okPack.stderr);
	const v = run(d, 'verify', out, '--json');
	assert.equal(v.status, 0, v.stdout + v.stderr);
	const vj = JSON.parse(v.stdout);
	assert.equal(vj.confirm.tier, 3);
	assert.ok(vj.confirm.permissions.some((p) => p.id === 'network:integrate.api.nvidia.com'));
	assert.ok(vj.confirm.permissions.some((p) => p.id === 'vault_grant'));

	// Declared permissions and tier consistency are still enforced under --allow-live.
	const listing = JSON.parse(fs.readFileSync(path.join(nimDir, 'bolt-app.json'), 'utf8'));
	write(path.join(nimDir, 'bolt-app.json'), JSON.stringify({ ...listing, tier: 2, permissions: ['network'] }));
	const badDecl = run(d, 'lint', 'apps/nemoclaw-nim', '--allow-live', '--json');
	assert.equal(badDecl.status, 1);
	const badCodes = JSON.parse(badDecl.stdout).reports[0].findings.map((f) => f.code);
	assert.ok(badCodes.includes('tier_understated'));
	assert.ok(badCodes.includes('permission_undeclared'));
	write(path.join(nimDir, 'bolt-app.json'), JSON.stringify(listing));

	// Adding scripts/* to a declarative live app must still fail with tier3_not_accepted under --allow-live.
	write(path.join(nimDir, 'scripts', 'nemoclaw-nim__extra.py'), 'print(1)\n');
	const withScript = run(d, 'lint', 'apps/nemoclaw-nim', '--allow-live', '--json');
	assert.equal(withScript.status, 1);
	assert.ok(JSON.parse(withScript.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));
	fs.rmSync(path.join(nimDir, 'scripts'), { recursive: true, force: true });

	// Removing allowed_hosts must still fail with tier3_not_accepted under --allow-live.
	const nimYamlPath = path.join(nimDir, 'utilities', 'nemoclaw-nim.yaml');
	const nimYaml = fs.readFileSync(nimYamlPath, 'utf8');
	write(nimYamlPath, nimYaml.replace(/  allowed_hosts:\n    - integrate\.api\.nvidia\.com\n/, ''));
	const noHosts = run(d, 'lint', 'apps/nemoclaw-nim', '--allow-live', '--json');
	assert.equal(noHosts.status, 1);
	assert.ok(JSON.parse(noHosts.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));

	// Loopback live-pulse-ws must still fail with tier3_not_accepted under --allow-live.
	const pulseLint = run(REPO, 'lint', 'kit/examples/live-pulse-ws', '--allow-live', '--json');
	assert.equal(pulseLint.status, 1);
	assert.ok(JSON.parse(pulseLint.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));

	// Direct lint on kit/examples/nemoclaw-nim with --allow-live must NOT emit tier3_not_accepted.
	const repoNim = run(REPO, 'lint', 'kit/examples/nemoclaw-nim', '--allow-live', '--json');
	assert.ok(!JSON.parse(repoNim.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));

	// Bridge script app and http_local app must still fail with tier3_not_accepted under --allow-live.
	const bDir = path.join(d, 'apps', 'bridge-demo');
	write(path.join(bDir, 'bolt-app.json'), JSON.stringify({
		schema_version: 1, id: 'bridge-demo', title: 'Bridge', role: 'Test', saves: 'Time',
		author: { name: 'Tester' }, tier: 3, permissions: ['runs_commands'],
		tests: [{ kind: 'transform', name: 't', target: 'bridge-demo', input: '', expect: '' }],
	}));
	write(path.join(bDir, 'utilities', 'bridge-demo.yaml'), 'schema_version: 1\nruntime: bridge\nid: bridge-demo\nchip: bridge-demo\ntitle: "Bridge"\nemits: Generic\nbridge:\n  command:\n    macos: "python3 {{scripts_dir}}/bridge-demo__run.py"\n  parse: json\n  timeout_seconds: 10\npresentation:\n  widget: list\n');
	write(path.join(bDir, 'scripts', 'bridge-demo__run.py'), 'print("[]")\n');
	const br = run(d, 'lint', 'apps/bridge-demo', '--allow-live', '--json');
	assert.equal(br.status, 1);
	assert.ok(JSON.parse(br.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));

	const hDir = path.join(d, 'apps', 'http-demo');
	write(path.join(hDir, 'bolt-app.json'), JSON.stringify({
		schema_version: 1, id: 'http-demo', title: 'HTTP', role: 'Test', saves: 'Time',
		author: { name: 'Tester' }, tier: 3, permissions: ['network'],
		tests: [{ kind: 'transform', name: 't', target: 'http-demo', input: '', expect: '' }],
	}));
	write(path.join(hDir, 'utilities', 'http-demo.yaml'), 'schema_version: 1\nruntime: http_local\nid: http-demo\nchip: http-demo\ntitle: "HTTP"\nemits: Generic\nhttp:\n  port: 8080\n  request: { path: /x }\n  parse: json\n  timeout_seconds: 5\npresentation:\n  widget: list\n');
	const hr = run(d, 'lint', 'apps/http-demo', '--allow-live', '--json');
	assert.equal(hr.status, 1);
	assert.ok(JSON.parse(hr.stdout).reports[0].findings.some((f) => f.code === 'tier3_not_accepted'));
});
