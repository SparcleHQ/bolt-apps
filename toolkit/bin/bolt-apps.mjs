#!/usr/bin/env node
// bolt-apps: the Bolt Apps author toolkit. Zero dependencies, Node 18 or newer.
//   new <id> [--type snippet|search|transform|recognizer]   start an app from a working template
//   lint [path]                                             offline shape checks (not the full checker)
//   keygen [--out file]                                     make your signing key
//   pack <app-folder> [--key file] [--out file] [--personal]  build and self-sign a .boltpack
//   verify <app-folder | file.boltpack> [--json]            the checks Bolt runs at install, offline, with the fix for each problem
// The pack layout and hash are Bolt's own (bolt-manifest-verify). Bolt checks every pack again at install.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { readPack, contentHash, sha, PACK_MAX_BYTES } from '../lib/pack.mjs';
export { readPack, contentHash } from '../lib/pack.mjs';
import { checkManifests, confirmPreview, checkPackShape, kindForManifestPath, listingMismatchProblems, listingProblems, legacyListingProblems, topLevelKeyProblems, FIXES } from '../lib/verify.mjs';
import { get, str, notYamlHint } from '../lib/yamlsubset.mjs';
import { assessYaml, isDeclarativeLiveGalleryEligible, plainPermission, listingPermissions, plainName, dataFilesUsed, escapeProblem, ASSESS_CODES, MAX_HASHED_FILE_BYTES } from '../lib/assess.mjs';
export { isDeclarativeLiveGalleryEligible } from '../lib/assess.mjs';
import { scanSensitive } from '../lib/sensitive.mjs';
import { iconProblem, chipMismatch, pipeNotSupportedProblems } from '../lib/assess.mjs';
import { versionProblem, layoutProblems, namespaceProblems } from '../lib/boltrules.mjs';
import { cmdMigrate } from '../lib/migrate.mjs';
import { newList, newFromTemplate, listTemplates, hasTemplate, runApp, regen, upgradeKit, ship, doctor, staleCloneNote, bump } from '../lib/workflow.mjs';
import { exportShared } from '../lib/shared.mjs';
import { versionText } from '../lib/version.mjs';
import { thinEngineName, thinAppDir, readScript, ENGINE_SRC } from '../lib/engine.mjs';
import { checkApp, formatReport, reportOk, platformFindings, vendorKit, OSES } from '../lib/check.mjs';

const ID = /^[a-z0-9][a-z0-9-]{0,63}$/, KEY = /^[a-z][a-z0-9_-]{0,23}$/, PREFIX = /^[a-z][a-z0-9]{0,11}$/;
const PERMS = ['reads_clipboard', 'reads_launcher_input', 'copies_to_clipboard', 'runs_commands', 'network', 'files', 'agent_tools', 'vault_grant'];
const DEFAULT_KEY = path.join(os.homedir(), '.bolt-apps', 'key.pem');
const die = (m, code = 2) => { console.error(`bolt-apps: ${m}`); process.exit(code); };
const rd = (f) => fs.readFileSync(f, 'utf8');
const isObj = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);

// ---------- engine config.json: unknown top-level keys, an http:// base_url ----------
// The shared engine reads exactly these top-level keys of scripts/<id>__config.json (kit/python/bolt_app_engine.py); anything else is ignored without a word,
// so a typo such as "viewz" would leave the app with no views. Only apps driven by the engine (scripts/<id>__engine.py) are checked: a custom script owns its own keys.
export const ENGINE_CONFIG_KEYS = ['app', 'api', 'cache', 'endpoints', 'stats', 'overview', 'views', 'mode', 'form', 'lookup', 'maps'];
const editDistance = (a, b) => { const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]); for (let j = 1; j <= b.length; j++) d[0][j] = j; for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); return d[a.length][b.length]; };
export function engineConfigProblems(dir, id) {
	const out = [], cfgFile = path.join(dir, 'scripts', `${id}__config.json`), rel = `scripts/${id}__config.json`;
	if (!fs.existsSync(path.join(dir, 'scripts', `${id}__engine.py`)) || !fs.existsSync(cfgFile)) return out;
	let cfg; try { cfg = JSON.parse(rd(cfgFile)); } catch { return out; }   // an unreadable file is reported where it is read
	if (!isObj(cfg)) return out;
	for (const k of Object.keys(cfg)) if (!ENGINE_CONFIG_KEYS.includes(k)) {
		const near = ENGINE_CONFIG_KEYS.filter((x) => editDistance(k, x) <= 2).sort((x, y) => editDistance(k, x) - editDistance(k, y))[0];
		out.push({ level: 'warning', code: 'config_key_unknown', message: `${rel} has the key "${k}", which the engine does not read, so it does nothing${near ? `. Did you mean "${near}"?` : ''} The keys it reads are ${ENGINE_CONFIG_KEYS.join(', ')}`, path: rel });
	}
	const base = isObj(cfg.api) && typeof cfg.api.base_url === 'string' ? cfg.api.base_url.trim() : '';
	if (/^http:\/\//i.test(base) && !/^http:\/\/(localhost|127\.0\.0\.1|\[::1\])([:/]|$)/i.test(base)) out.push({ level: 'warning', code: 'api_base_url_http', message: `api.base_url in ${rel} starts with http://, so what the app sends, including your key, crosses the network unencrypted. Use https:// unless the service really has no https`, path: rel });
	return out;
}

// ---------- lint ----------
// Skip only these OS and Git names, including case variants on case-insensitive file systems. Other root and content dot files are checked.
const LEFTOVER = /^(\.DS_Store|Thumbs\.db|desktop\.ini|\.git|\.gitignore|\.gitattributes)$/i;
// opts.personal: the app is for its author's own use (tier 3 and script apps allowed). The gallery rules are the default.
// opts.allowLive: gallery opt-in for zero-script declarative runtime: live apps with non-loopback https/wss endpoints and allowed_hosts.
// opts.allowTier3: reviewed gallery opt-in for Tier 3 script and loopback apps (still runs gallery leak/sensitivity scanning).
export function lintApp(dir, opts = {}) {
	const personal = opts.personal === true;
	const allowLive = opts.allowLive === true;
	const allowTier3 = opts.allowTier3 === true;
	const allowScripts = personal || allowTier3;
	const out = [], add = (level, code, message, p) => out.push({ level, code, message, path: p });
	const E = (c, m, p) => add('error', c, m, p), W = (c, m, p) => add('warning', c, m, p);
	const isLoopbackUrlFinding = (sf) => sf.code === 'sensitive_internal_url' && /\b(?:127\.0\.0\.1|localhost|\[::1\])\b/i.test(sf.message);
	const scanGalleryText = (text, rel) => {
		if (personal) return;
		for (const sf of scanSensitive(text, rel)) {
			if (allowTier3 && isLoopbackUrlFinding(sf)) continue;
			out.push(sf);
		}
	};
	const id = path.basename(path.resolve(dir));
	let app, listingRaw;
	try { listingRaw = rd(path.join(dir, 'bolt-app.json')); app = JSON.parse(listingRaw); } catch (e) { E('listing_unreadable', `bolt-app.json is missing or not JSON: ${e.message}`, 'bolt-app.json'); return { id, out, app: null, files: {} }; }
	if (!isObj(app)) { E('listing_unreadable', 'bolt-app.json must be a JSON object', 'bolt-app.json'); return { id, out, app: null, files: {} }; }
	scanGalleryText(listingRaw, 'bolt-app.json');
	try { const readmePath = path.join(dir, 'README.md'); if (fs.statSync(readmePath).isFile()) scanGalleryText(rd(readmePath), 'README.md'); } catch { /* README.md optional */ }
	if (app.schema_version !== 1) E('schema_version', 'schema_version must be 1', 'bolt-app.json');
	if (app.id !== id || !ID.test(String(app.id))) E('id_mismatch', `id must match ${ID} and equal the folder name "${id}"`, 'bolt-app.json');
	for (const k of ['title', 'role', 'saves']) if (typeof app[k] !== 'string' || !app[k].trim()) E('field_missing', `${k} is required`, 'bolt-app.json');
	{ const todo = ['summary', 'role', 'saves'].filter((k) => typeof app[k] === 'string' && /\bTODO\b/.test(app[k])); if (isObj(app.author) && typeof app.author.name === 'string' && /\bTODO\b/.test(app.author.name)) todo.push('author.name'); if (todo.length) W('listing_todo', `${todo.join(', ')} in bolt-app.json still ${todo.length > 1 ? 'say' : 'says'} TODO (./bolt-apps new leaves ${todo.length > 1 ? 'them' : 'it'} for you). Write one real line each before you share the pack`, 'bolt-app.json'); }
	// The description is SHIPPED (utilities/<id>.yaml, shown in the launcher): a TODO there reaches the people who install the pack. A warning, not an error: the pack still builds.
	{ const where = []; try { for (const y of fs.existsSync(path.join(dir, 'utilities')) ? fs.readdirSync(path.join(dir, 'utilities')).filter((f) => /\.ya?ml$/.test(f)) : []) if (/^description:\s*["']?TODO\b/m.test(rd(path.join(dir, 'utilities', y)))) where.push(`utilities/${y}`); } catch { /* unreadable: other checks say so */ }
	  try { const sd = path.join(dir, 'scripts'); for (const c of fs.existsSync(sd) ? fs.readdirSync(sd).filter((f) => f.endsWith('__config.json')) : []) { const j = JSON.parse(rd(path.join(sd, c))); if (j && j.app && typeof j.app.description === 'string' && /^TODO\b/.test(j.app.description)) where.push(`scripts/${c}`); } } catch { /* not an engine config */ }
	  if (where.length) W('description_todo', `your app description still says TODO (${where.join(', ')}). It is shipped in the pack and shown in the launcher: write one line about what the app shows in the config's app.description and regenerate the app file`, where[0]); }
	if (!app.author || typeof app.author.name !== 'string' || !app.author.name.trim()) E('field_missing', 'author.name is required', 'bolt-app.json');
	if (app.author?.link && !String(app.author.link).startsWith('https://')) E('author_link', 'author.link must start with https://', 'bolt-app.json');
	// files
	const files = { snippets: [], search_engines: [], utilities: [] }, scripts = [], assessed = [], sizes = {};
	if (allowScripts) files.scripts = scripts;
	for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
		if (LEFTOVER.test(ent.name)) continue; // what Finder, Explorer and git leave in a folder is skipped, never packed
		if (ent.isFile() && (ent.name === 'bolt-app.json' || ent.name === 'README.md' || ent.name.endsWith('.boltpack'))) continue; // a pack built here earlier is never packed
		if (allowScripts && ((ent.isFile() && (ent.name === 'check.json' || ent.name === 'bolt_app_kit.lock.json')) || (ent.isDirectory() && (ent.name === 'fixtures' || ent.name === 'golden')))) continue; // author-side only, never packed
		if (allowScripts && ent.isDirectory() && ent.name === 'scripts') {
			// What the launcher refuses is a link, an odd name, a case clash, a file that is also a folder, or a script another app already owns: every file here must be named <app id>__<name>.
			const walk = (rel) => {
				for (const f of fs.readdirSync(path.join(dir, 'scripts', rel), { withFileTypes: true })) {
					if (f.name.startsWith('.') || f.name === '__pycache__' || LEFTOVER.test(f.name)) continue; // editor and OS leftovers are never packed
					const r = rel ? `${rel}/${f.name}` : f.name;
					if (f.isSymbolicLink()) E('script_symlink', `scripts/${r} is a symlink. Bolt refuses a script that is a link ("is a link, not a file"), and a pack cannot carry one. Copy the real file in`, `scripts/${r}`);
					else if (f.isDirectory()) walk(r);
					else if (!f.isFile()) E('script_not_plain', `scripts/${r} is not a plain file (a folder-like, device or pipe entry). Bolt refuses it ("is not a plain file")`, `scripts/${r}`);
					else if (`manifests/scripts/${r}`.length > 100) E('app_file_name', `the name is too long: <app id>__<name> is ${r.split('/').pop().length} characters. Bolt accepts up to 128 characters per name (ids are up to 64, and every file starts with <app id>__, which counts), and this toolkit can pack at most 82 for a script name (a pack path manifests/scripts/<name> may be 100 characters). Shorten the file name or the app id`, `scripts/${r}`);
					else if (!r.split('/').every(plainName)) E('script_name', r.split('/').some((s) => s.length > 128) ? `the name is ${r.length} characters; Bolt allows at most 128 per name, and every file starts with <app id>__ (up to 64 characters), which counts. Shorten the file name or the app id` : 'a script name may use only letters, digits, . _ and -, and may not start or end with a dot (Bolt refuses the whole pack otherwise)', `scripts/${r}`);
					else {
						scripts.push(r);
						try { sizes[r] = fs.statSync(path.join(dir, 'scripts', r)).size; } catch { /* listed above */ }
						if (allowTier3 && !personal && /\.(py|json|ya?ml|sh|txt|md)$/i.test(f.name) && !f.name.endsWith('__bolt_app_kit.py')) {
							try { scanGalleryText(readScript(dir, r, app.id, 'utf8'), `scripts/${r}`); } catch { /* checked elsewhere */ }
						}
					}
				}
			};
			walk('');
			{ const te = thinEngineName(dir, app.id); if (te) { scripts.push(te); try { sizes[te] = fs.statSync(ENGINE_SRC).size; } catch { /* reported when the pack is written */ } } }   // a thin app: the pack carries the one shared engine (toolkit/lib/engine.mjs)
			for (const cp of engineConfigProblems(dir, app.id)) (cp.level === 'warning' ? W : E)(cp.code, cp.message, cp.path);
			for (const lp of layoutProblems(scripts)) E(lp.code, lp.message, 'scripts');
			for (const np of namespaceProblems(scripts, app.id)) E(np.code, np.message, `scripts/${np.file}`);
			continue;
		}
		if (ent.isDirectory() && Object.hasOwn(files, ent.name)) {
			for (const f of fs.readdirSync(path.join(dir, ent.name))) {
				if (LEFTOVER.test(f)) continue; // never packed
				const okExt = ent.name === 'utilities' ? /\.ya?ml$/.test(f) : f.endsWith('.json');
				if (okExt) files[ent.name].push(f); else E('unknown_file', 'not an allowed file here', `${ent.name}/${f}`);
			}
		} else E('unknown_file', 'only bolt-app.json, README.md, snippets/, search_engines/ and utilities/ are allowed', ent.name);
	}
	const hasScripts = (() => {
		try { return fs.statSync(path.join(dir, 'scripts')).isDirectory(); } catch { return false; }
	})();
	const targets = new Set(), perms = new Set(), yids = []; let tier = 0;
	const engine = allowScripts && typeof app.id === 'string' && fs.existsSync(path.join(dir, 'scripts', `${app.id}__engine.py`));   // built from the portal template: the app file is generated as utilities/<id>.yaml
	const need = (...p) => p.forEach((x) => perms.add(x));
	// How to move from the app file at rel to utilities/<id>.yaml after `regen` writes that file. A name that differs only in case is one file where case is ignored
	// (the macOS default): writing utilities/<id>.yaml lands in it and deleting it would delete the new file, so it is renamed first instead.
	const afterRegen = (rel, regen) => { const t = `utilities/${app.id}.yaml`, R = regen.charAt(0).toUpperCase() + regen.slice(1); return rel === t ? R : rel.toLowerCase() === t.toLowerCase() ? `Rename it (the names differ only in case, so a file system that ignores case treats them as one file): mv ${rel} ${t}, then ${regen}` : `${R}, then delete ${rel}`; };
	for (const f of files.snippets) {
		const p = `snippets/${f}`; tier = Math.max(tier, 1);
		const raw = rd(path.join(dir, p));
		scanGalleryText(raw, p);
		let s; try { s = JSON.parse(raw); } catch (e) { E('bad_json', e.message, p); continue; }
		if (!isObj(s)) { E('bad_json', 'must be a JSON object', p); continue; }
		if (!KEY.test(s.key || '')) E('snippet_key', `key must match ${KEY}`, p);
		if (!s.label) E('field_missing', 'label is required', p);
		if (typeof s.content !== 'string' || !s.content || s.content.length > 10000) E('snippet_content', 'content must be 1 to 10,000 characters', p);
		else if (/\{clipboard[|}]/.test(s.content)) need('reads_clipboard');
		need('copies_to_clipboard'); targets.add(`snippet:${s.key}`);
	}
	for (const f of files.search_engines) {
		const p = `search_engines/${f}`; tier = Math.max(tier, 1);
		const raw = rd(path.join(dir, p));
		scanGalleryText(raw, p);
		let s; try { s = JSON.parse(raw); } catch (e) { E('bad_json', e.message, p); continue; }
		if (!isObj(s)) { E('bad_json', 'must be a JSON object', p); continue; }
		if (!PREFIX.test(s.id || '')) E('search_prefix', `id (the prefix) must match ${PREFIX}`, p);
		if (!s.name) E('field_missing', 'name is required', p);
		const u = String(s.urlTemplate || '');
		if (!u.startsWith('https://')) E('search_url', 'urlTemplate must start with https://', p);
		else { if (u.split('{q}').length > 2) E('search_url', 'at most one {q}', p); try { need(`opens_links:${new URL(u.replace('{q}', 'x')).hostname}`); } catch { E('search_url', 'urlTemplate is not a URL', p); } }
		targets.add(`search:${s.id}`);
	}
	for (const f of files.utilities) {
		const p = `utilities/${f}`; const y = rd(path.join(dir, p));
		scanGalleryText(y, p);
		const esc_ = allowScripts ? escapeProblem(y) : null; if (esc_) E(esc_.code, esc_.message, p);
		{ const ia = assessYaml(y, undefined, {}); const ic = ia.tree ? str(get(ia.tree, 'icon')?.value) : undefined; const ip = ic && iconProblem(ic); if (ip) W('icon_unknown', `${p}: ${ip} (a warning here: the launcher still shows the app; an icon in scripts/config.json is an error because the kit refuses it)`, p); }
		const a = assessYaml(y, undefined, { platforms: app.platforms, pack: allowScripts, minBolt: app.min_bolt_version, minBoltKnown: true }), rt = a.runtime, yid = a.unknown || !a.tree ? undefined : (str(get(a.tree, 'id')?.value) || '').trim() || undefined;
		if (a.unknown) { tier = 3; E('yaml_unreadable_here', `this tool cannot interpret ${a.why}, so it cannot tell what the app can do; Bolt may read it differently. Write plain YAML in the supported subset (see AGENTS.md section 2). ${notYamlHint(y, thinAppDir(dir))}`.trim(), p); if (allowScripts) assessed.push(a); continue; }
		if (yid && ID.test(yid)) yids.push([f, yid]);   // an id Bolt refuses outright is its own finding (verify: id_invalid); comparing it with names would only repeat that
		// utilities/<id>.yaml: the gallery (AGENTS.md section 9) and an app generated by the engine template name the file for the id inside it. Another script app may
		// name its file otherwise (several kit examples do), so there it is a warning.
		if (yid && ID.test(yid) && f.replace(/\.ya?ml$/, '') !== yid) (personal && !engine ? W : E)('utilities_name_mismatch', `${p} holds the app "${yid}"; the file name must be the id${engine ? `. ${afterRegen(p, `generate it again: ${thinAppDir(dir) ? `./bolt-apps regen <app folder>` : `python3 scripts/${app.id}__engine.py --emit-yaml > utilities/${app.id}.yaml`}`)}` : `: rename it to utilities/${yid}.yaml`}${personal && !engine ? '. A warning for a script app; the engine template and the gallery refuse it' : ''}`, p);
		if (!allowScripts) for (const pr of pipeNotSupportedProblems(a.tree)) W(pr.code, `${p}: ${pr.message}`, p);
		if (allowScripts) {
			if (`manifests/utilities/${f}`.length > 100) E('app_file_name', 'the name is too long for a pack (manifests/utilities/<name> must be at most 100 bytes)', p);
			if (!plainName(f)) E('app_file_name', 'a file name may use only letters, digits, . _ and -, and may not start or end with a dot (Bolt refuses the whole pack otherwise)', p);
			assessed.push(a);
			{ const cm = chipMismatch(a.tree); if (cm) W('description_chip_mismatch', `the description or placeholder says to type ${cm.wrong.join(', ')}, but this app's chip is =${cm.chip}. A copied template keeps its old words`, p); }
			if (a.runtime === undefined) E('field_missing', 'runtime is required', p);
			for (const pr of a.problems) out.push({ level: pr.level || 'error', code: pr.code, message: pr.message, path: p, ...(pr.line ? { line: pr.line } : {}) });
			// a top-level key Bolt does not know, or one for company-managed apps only: Bolt refuses the whole file (verify reports these from checkManifests)
			for (const pr of topLevelKeyProblems(a.tree)) out.push({ level: 'error', code: pr.code, message: pr.message, path: p, ...(pr.line ? { line: pr.line } : {}) });
			{ const cch = a.tree ? (str(get(a.tree, 'chip')?.value) || '').trim() : ''; if (yid && cch && /^[a-z0-9][a-z0-9-]{0,63}$/.test(cch) && /^[a-z0-9][a-z0-9-]{0,63}$/.test(yid) && cch !== yid) E('chip_not_id', `chip "${cch}" is not the id "${yid}". Bolt only runs an app whose chip equals its id (the launcher looks apps up by id): set chip to ${yid}`, p); }
			if (!yid) E('field_missing', 'id is required', p);
			tier = Math.max(tier, a.tier); for (const x of a.permissions) perms.add(x);
			continue;
		}
		if (rt === undefined) { E('field_missing', 'runtime is required', p); continue; }
		if (rt === 'live' && allowLive) {
			tier = Math.max(tier, 3);
			if (hasScripts) { E('tier3_not_accepted', 'runtime: live with scripts/ is not accepted in the gallery; declarative live apps must have zero local scripts', p); continue; }
			if (!isDeclarativeLiveGalleryEligible(a)) { E('tier3_not_accepted', `${a.reasons[0] || 'this runtime: live app is not eligible for --allow-live'}; only zero-script declarative runtime: live apps with a non-loopback https:// or wss:// endpoint, non-empty live.allowed_hosts covering it, no detect/bridge/http blocks, and bounded actions are allowed here`, p); continue; }
			need(...listingPermissions(a.permissions).filter((x) => PERMS.includes(x) || x.startsWith('opens_links:')));
			for (const x of checkManifests([{ path: p, kind: 'user_utility', content: Buffer.from(y) }], { platforms: app.platforms, appId: app.id, minBolt: app.min_bolt_version, minBoltKnown: true }).findings) if (x.code !== 'script_mentions') out.push({ level: x.level, code: x.code, message: x.message, path: p, ...(x.line ? { line: x.line } : {}) });
			if (!yid) E('field_missing', 'id is required', p); else targets.add(`transform:${yid}`), targets.add(`recognizer:${yid}`);
			continue;
		}
		if (rt !== 'transform') { tier = 3; E('tier3_not_accepted', `runtime "${rt}" runs commands or the network; only runtime: transform is allowed here`, p); continue; }
		if (a.tier >= 3 || a.permissions.includes('runs_own_command_on_press')) { tier = 3; E('tier3_not_accepted', `${a.reasons[0] || (a.tier < 3 ? 'it has a button that runs a command (Bolt rates it tier 2, the gallery does not take it)' : 'it can act outside Bolt')}; only apps that act inside Bolt (no detect block, fixed https links) are allowed here`, p); continue; }
		tier = Math.max(tier, 2); need(...a.permissions.filter((x) => PERMS.includes(x) || x.startsWith('opens_links:')));
		// The app file checks verify and pack --personal run (checkManifests: top-level and required keys, the runtime blocks, the launcher rules this toolkit
		// mirrors, pipe step names and counts, pattern counts and regex lengths). Not everything Bolt refuses is among them. The install prompt text search
		// (script_mentions) is a note for self-signed packs only.
		for (const x of checkManifests([{ path: p, kind: 'user_utility', content: Buffer.from(y) }], { platforms: app.platforms, appId: app.id, minBolt: app.min_bolt_version, minBoltKnown: true }).findings) if (x.code !== 'script_mentions') out.push({ level: x.level, code: x.code, message: x.message, path: p, ...(x.line ? { line: x.line } : {}) });
		if (!yid) E('field_missing', 'id is required', p); else targets.add(`transform:${yid}`), targets.add(`recognizer:${yid}`);
	}
	const cfgRel = allowScripts ? ['config.json', `${app.id}__config.json`].find((n) => fs.existsSync(path.join(dir, 'scripts', n))) : undefined;
	if (cfgRel) {   // a kit app keeps its row icons in scripts/<app id>__config.json
		try { const walk = (o, at) => { if (Array.isArray(o)) o.forEach((v, i) => walk(v, `${at}[${i}]`)); else if (isObj(o)) for (const [k, v] of Object.entries(o)) { if (k === 'icon' && typeof v === 'string') { const ip = iconProblem(v); if (ip) E('icon_unknown', `scripts/${cfgRel} ${at ? at + '.' : ''}icon: ${ip}`, `scripts/${cfgRel}`); } walk(v, at ? `${at}.${k}` : k); } }; walk(JSON.parse(rd(path.join(dir, 'scripts', cfgRel))), ''); } catch { /* an unreadable config.json is the script's own error */ }
		// In an engine app the config's app.id is the id the app file is generated with: it, the app file and bolt-app.json (the folder name) must agree.
		// Another script app's config is its own data, and its app.id may mean something else, so it is not compared.
		let cid; if (engine) try { const j = JSON.parse(rd(path.join(dir, 'scripts', cfgRel))); if (isObj(j) && isObj(j.app) && typeof j.app.id === 'string') cid = j.app.id; } catch { /* as above */ }
		if (cid !== undefined && cid !== app.id) E('config_id_mismatch', `scripts/${cfgRel} says app.id "${cid}", but bolt-app.json and the folder name say "${app.id}". Set app.id (and app.chip) to ${app.id} in the config and generate the app file again`, `scripts/${cfgRel}`);
		if (cid !== undefined && !yids.some(([, i]) => i === app.id)) for (const [f, i] of yids) if (i && i !== app.id) E('utilities_id_mismatch', `utilities/${f} has the id "${i}", but bolt-app.json and the folder name say "${app.id}". Set app.id to ${app.id} in scripts/${cfgRel}${f === `${app.id}.yaml` ? ` and generate the app file again as utilities/${app.id}.yaml` : f.toLowerCase() === `${app.id}.yaml`.toLowerCase() ? `, rename the file (mv utilities/${f} utilities/${app.id}.yaml) and generate the app file again as utilities/${app.id}.yaml` : `, generate the app file again as utilities/${app.id}.yaml and delete utilities/${f}`}`, `utilities/${f}`);
	}
	if (allowScripts && files.utilities.length > 1) {
		// A copy that regenerates utilities/<new>.yaml but leaves the old file behind would pack two apps. If one file already carries this app's id,
		// any other file with a different id is the leftover.
		const ids = files.utilities.map((f) => { const a = assessYaml(rd(path.join(dir, `utilities/${f}`)), undefined, {}); return [f, a.unknown || !a.tree ? undefined : (str(get(a.tree, 'id')?.value) || '').trim() || undefined]; });
		if (ids.some(([, i]) => i === app.id)) for (const [f, i] of ids) if (i && i !== app.id) E('utilities_stale_copy', `utilities/${f} has the id "${i}", but this app is "${app.id}" and another file here already has that id. A copy left the old app file behind, and the pack would carry two apps. Delete utilities/${f}`, `utilities/${f}`);
	}
	if (allowScripts && scripts.length) {
		tier = 3; perms.add('runs_commands');
		if (assessed.some((a) => a.runtime === 'live')) E('live_scripts_not_allowed', 'runtime: live packs run zero local code and cannot bundle scripts/* files', 'scripts');
	}
	if (allowScripts) {
		const have = new Set(scripts);
		for (const a of assessed) for (const r of a.refs) if (!have.has(r)) E('script_missing', `${a.id} runs scripts/${r} but the app has no such file. Bolt would install the app and it would fail when run`, 'utilities');
		const used = new Set(assessed.flatMap((a) => [...a.refs]));
		const usedAll = dataFilesUsed(used, scripts, (n) => readScript(dir, n, app.id, 'utf8'));
		// The launcher: a script over 2 MB cannot be hashed, so Bolt calls it "too large to check" and will not run an app that names it
		for (const sc of scripts) if (sizes[sc] > MAX_HASHED_FILE_BYTES) (used.has(sc) ? E : W)('script_too_large', `scripts/${sc} is ${(sizes[sc] / 1048576).toFixed(1)} MB; Bolt hashes a script only up to 2 MB and refuses to run an app that names a larger one`, `scripts/${sc}`);
		for (const sc of scripts) if (!usedAll.has(sc)) W('script_unused', `scripts/${sc} is not named by {{scripts_dir}}/${sc} in any app file`, `scripts/${sc}`);
	}
	if (allowTier3 && !personal) {
		const vf = [];
		for (const f of files.utilities) vf.push({ path: `utilities/${f}`, kind: 'user_utility', content: Buffer.from(rd(path.join(dir, 'utilities', f))) });
		for (const sc of scripts) vf.push({ path: `scripts/${sc}`, kind: 'script', content: readScript(dir, sc, app.id) });
		for (const x of checkManifests(vf, { platforms: app.platforms, appId: app.id, minBolt: app.min_bolt_version, minBoltKnown: true }).findings) {
			if (x.code !== 'script_mentions') out.push({ level: x.level, code: x.code, message: x.message, path: x.file || 'utilities', ...(x.line ? { line: x.line } : {}) });
		}
	}
	if (!tier || (allowScripts && !files.utilities.length && !files.snippets.length && !files.search_engines.length)) E('empty_app', 'the app holds no snippet, search engine or User App', '.');
	if (personal) { if (app.tier !== tier) W('tier_recomputed', `bolt-app.json says tier ${app.tier}; the content is tier ${tier}. The pack carries tier ${tier}`, 'bolt-app.json'); }
	else if (!Number.isInteger(app.tier) || app.tier < 1 || app.tier > 3) E('field_missing', 'tier must be 1, 2 or 3', 'bolt-app.json');
	else if (app.tier < tier) E('tier_understated', `declares tier ${app.tier} but the content needs tier ${tier}`, 'bolt-app.json');
	for (const x of platformFindings(app)) out.push(x);
	if (!Array.isArray(app.permissions)) E('field_missing', 'permissions must be an array', 'bolt-app.json');
	const declared = new Set((Array.isArray(app.permissions) ? app.permissions : []).filter((x) => typeof x === 'string'));
	// opens_links with no host is what pack --personal lists for a link that is not a fixed https address, and the listing schema allows it
	for (const x of declared) if (!PERMS.includes(x) && !/^opens_links(:[a-z0-9.:-]+)?$/.test(x)) E('permission_unknown', `unknown permission "${x}"`, 'bolt-app.json');
	const requiredPerms = allowTier3
		? listingPermissions(perms).filter((x) => PERMS.includes(x) || /^opens_links(:[a-z0-9.:-]+)?$/.test(x))
		: perms;
	if (!personal) for (const x of requiredPerms) if (!declared.has(x)) E('permission_undeclared', `content needs "${x}" but bolt-app.json does not declare it`, 'bolt-app.json');
	if (personal) {
		// The install prompt and `verify` show the permissions computed from the app files; bolt-app.json permissions is listing text only.
		const comp = new Set(listingPermissions(perms).filter((x) => PERMS.includes(x) || /^opens_links:/.test(x)));
		const missing = [...comp].filter((x) => !declared.has(x)), ignored = [...declared].filter((x) => !comp.has(x));
		if (missing.length) W('permissions_differ', `bolt-app.json permissions and the permissions computed from the app files disagree${missing.length ? `; computed but not declared: ${missing.join(', ')}` : ''}${ignored.length ? `; declared but not computed: ${ignored.join(', ')} (verify and the install prompt never show these and nothing checks them: keep one only if it is true of the app, for example network for a script that makes web requests)` : ''}. The computed list wins for what verify and the install prompt show; bolt-app.json is listing text`, 'bolt-app.json');
	}
	for (const x of declared) if (!perms.has(x) && (PERMS.includes(x) || x === 'opens_links') && tier < 3 && !personal) W('permission_unused', `"${x}" is declared but nothing uses it`, 'bolt-app.json');
	// tests
	const tests = (Array.isArray(app.tests) ? app.tests : []).filter(isObj);
	if (!tests.length && !allowScripts) E('no_tests', 'every content file needs at least one test in bolt-app.json', 'bolt-app.json');
	const covered = new Set();
	for (const t of tests) {
		covered.add(`${t.kind}:${t.target}`);
		if (t.kind === 'recognizer' && !(Array.isArray(t.negative) && t.negative.length)) E('recognizer_no_negative', 'a recognizer test needs at least one negative sample', 'bolt-app.json');
		if (!['snippet', 'search', 'transform', 'recognizer'].includes(t.kind)) E('test_kind', `unknown test kind "${t.kind}"`, 'bolt-app.json');
	}
	if (!allowScripts) for (const t of targets) if (!covered.has(t)) { const [k, n] = t.split(':'); if (k === 'snippet' || k === 'search' || ![...covered].some((c) => /^(transform|recognizer):/.test(c) && c.endsWith(`:${n}`))) { if (k !== 'recognizer') E('no_test_for', `no ${k} test targets "${n}"`, 'bolt-app.json'); } }
	return { id, out, app, files, tier, perms: [...perms], assessed };
}
function appDirs(target) {
	if (fs.existsSync(path.join(target, 'bolt-app.json'))) return [target];
	const root = fs.existsSync(path.join(target, 'apps')) ? path.join(target, 'apps') : target;
	return fs.readdirSync(root, { withFileTypes: true }).filter((e) => e.isDirectory() && fs.existsSync(path.join(root, e.name, 'bolt-app.json'))).map((e) => path.join(root, e.name));
}
function cmdLint(args) {
	const json = args.includes('--json'), personal = args.includes('--personal'), allowLive = args.includes('--allow-live'), allowTier3 = args.includes('--allow-tier3'), target = args.find((a) => !a.startsWith('--')) || '.';
	if (!fs.existsSync(target)) die(`no such folder: ${target}`);
	const dirs = appDirs(target); if (!dirs.length) die(`no Bolt Apps under ${target} (an app folder has a bolt-app.json)`);
	let bad = 0; const reports = [];
	for (const d of dirs) {
		const r = lintApp(d, { personal, allowLive, allowTier3 }), errs = r.out.filter((x) => x.level === 'error'); if (errs.length) bad++;
		// A script app or a tier 3 app fails the gallery rules (unknown_file, tier3_not_accepted) but is fine for your own use: say so, the way pack does.
		const hint = !personal && !allowTier3 && errs.some((e) => e.code === 'tier3_not_accepted' || e.code === 'unknown_file') && (() => { const pl = lintApp(d, { personal: true }); return pl.tier >= 3 && pl.out.every((x) => x.level !== 'error'); })()
			? `this app runs programs or reaches the network (tier 3), so the gallery cannot take it, but it is fine for your own use. Check it that way with: ./bolt-apps lint ${d} --personal` : '';
		reports.push({ app: r.id, ok: !errs.length, ...(hint ? { hint } : {}), findings: r.out.map((x) => ({ ...x, file: x.path, fix: FIXES[x.code] || x.message })) });   // file and fix as verify --json has them; path stays
		if (!json) { console.log(`${errs.length ? 'FAIL' : 'ok  '} ${r.id}`); for (const f of r.out) console.log(`     ${f.level} ${f.code}: ${f.message} (${f.path})`); if (hint) console.log(`     hint: ${hint}`); }
	}
	if (json) console.log(JSON.stringify({ ok: !bad, reports }, null, 2));
	else console.log(`\n${dirs.length - bad} of ${dirs.length} passed offline shape checks. This is not the full check: tests are not run. Bolt runs them when you add the app.`);
	process.exit(bad ? 1 : 0);
}

// ---------- new ----------
const TEMPLATES = {
	snippet: (id) => { const key = keyOf(id); return { tier: 1, perms: ['copies_to_clipboard'], summary: `Type ;${key}, fill in a name, get a greeting. Replace this with your text.`, files: { [`snippets/${key}.json`]: { key, label: id, content: 'Hello {input:Name=world}' } }, tests: [{ kind: 'snippet', name: 'fills the name', target: key, fields: { Name: 'Bolt' }, expect: 'Hello Bolt' }] }; },
	search: (id) => { const p = prefixOf(id); return { tier: 1, perms: ['opens_links:example.com'], summary: `Type ${p} and a query to search example.com. Replace the site.`, files: { [`search_engines/${p}.json`]: { id: p, name: id, urlTemplate: 'https://example.com/search?q={q}' } }, tests: [{ kind: 'search', name: 'builds the link', target: p, query: 'hello', expect: 'https://example.com/search?q=hello' }] }; },
	transform: (id) => ({ tier: 2, perms: ['copies_to_clipboard', 'reads_launcher_input'], summary: `Type =${id}, paste text, get it upper-cased. Replace the pipe steps.`, files: { [`utilities/${id}.yaml`]: `schema_version: 1\nruntime: transform\nid: "${id}"\nchip: "${id}"\ntitle: "${id}"\nicon: type\ndescription: Trim and upper-case what you paste\nemits: Generic\n\npresentation:\n  widget: detail\n\ntransform:\n  pipe:\n    - trim\n    - upper\n` }, tests: [{ kind: 'transform', name: 'trims and upper-cases', target: id, input: '  hello  ', expect: 'HELLO' }] }),
	recognizer: (id) => ({ tier: 2, perms: ['copies_to_clipboard', 'reads_launcher_input'], summary: 'Paste a ticket key like TKT-123 and get its link. Replace the pattern and links.', files: { [`utilities/${id}.yaml`]: `schema_version: 1\nruntime: transform\nid: "${id}"\nchip: "${id}"\ntitle: "${id}"\nicon: link\ndescription: Recognize a ticket key and copy its link\nemits: Generic\nplaceholder_examples:\n  - "TKT-123"\n\npresentation:\n  widget: detail\n\ntransform:\n  pipe:\n    - trim\n    - upper\n\nrecognize:\n  patterns:\n    - regex: "(TKT-\\\\d{1,6})"\n  reps:\n    - label: Link\n      template: "https://example.com/tickets/{1}"\n` }, tests: [{ kind: 'recognizer', name: 'recognizes ticket keys and nothing else', target: id, positive: ['TKT-123'], negative: ['TKT', 'TKT-', 'see TKT-123 here'], expect_rep: [{ input: 'TKT-123', label: 'Link', value: 'https://example.com/tickets/TKT-123' }] }] }),
};
const keyOf = (id) => { let k = id.replace(/[^a-z0-9_-]/g, '').slice(0, 24); return /^[a-z]/.test(k) ? k : `a${k}`.slice(0, 24); };
const prefixOf = (id) => { let k = id.replace(/[^a-z0-9]/g, '').slice(0, 12); return /^[a-z]/.test(k) ? k : `a${k}`.slice(0, 12); };
// The default author when --author is left out: a placeholder, never the OS login name (a pack is signed and shared with that name, so the person must choose it).
const DEFAULT_AUTHOR = 'TODO your name';
function flag(args, name, dflt) { const i = args.indexOf(name); return i >= 0 && args[i + 1] ? args[i + 1] : dflt; }
function cmdNew(args) {
	staleCloneNote();
	if (args[0] === '--list' || args[0] === 'list') return newList();
	const suppliedAuthor = flag(args, '--author', null);
	if (args.includes('--author') && (!suppliedAuthor?.trim() || suppliedAuthor.startsWith('--'))) die('--author requires a non-empty name');
	const author = suppliedAuthor ?? DEFAULT_AUTHOR;
	const authorNote = suppliedAuthor === null ? 'author.name in bolt-app.json says "TODO your name". Replace it with the name you want on the pack before you share it, or pass --author "Your name" to new.' : '';
	if (args.length >= 2 && !args[0].startsWith('--') && !args[1].startsWith('--') && hasTemplate(args[0])) return newFromTemplate(args[0], args[1], flag(args, '--dir', '.'), author, authorNote, { full: args.includes('--full') });
	const id = args.find((a) => !a.startsWith('--') && args[args.indexOf(a) - 1] !== '--type' && args[args.indexOf(a) - 1] !== '--dir' && args[args.indexOf(a) - 1] !== '--author');
	const type = flag(args, '--type', 'snippet'), root = flag(args, '--dir', 'apps');
	if (!id || !ID.test(id)) die(`usage: ./bolt-apps new <id> [--type ${Object.keys(TEMPLATES).join('|')}] [--dir apps] [--author "Your name"]\n  id: lowercase letters, digits and hyphens`);
	if (!TEMPLATES[type]) die(`unknown --type "${type}". Types: ${Object.keys(TEMPLATES).join(', ')}`);
	const dir = path.join(root, id); if (fs.existsSync(dir)) die(`${dir} already exists`);
	const t = TEMPLATES[type](id);
	for (const [f, c] of Object.entries(t.files)) { fs.mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); fs.writeFileSync(path.join(dir, f), typeof c === 'string' ? c : JSON.stringify(c, null, 2) + '\n'); }
	const listing = { schema_version: 1, id, title: id, role: 'Who this is for. Replace me.', saves: 'What it saves them. Replace me.', summary: t.summary, author: { name: author }, tier: t.tier, permissions: t.perms, tests: t.tests };
	fs.writeFileSync(path.join(dir, 'bolt-app.json'), JSON.stringify(listing, null, 2) + '\n');
	fs.writeFileSync(path.join(dir, 'README.md'), `# ${id}\n\n${t.summary}\n\n## Who it is for\n\n## What it saves\n\n## Permissions\n\n${t.perms.map((p) => `- \`${p}\``).join('\n')}\n\n## Sample\n\nShow one real input and output.\n`);
	console.log(`created ${dir} (${type}, tier ${t.tier})\nnext: edit it, then  ./bolt-apps lint ${dir}  and  ./bolt-apps pack ${dir}`);
	if (authorNote) console.log(authorNote);
}

// ---------- keys, tar, pack, verify ----------
function cmdKeygen(args) {
	const out = flag(args, '--out', DEFAULT_KEY);
	if (fs.existsSync(out)) die(`${out} already exists; refusing to overwrite a signing key`);
	if (path.resolve(out).startsWith(process.cwd() + path.sep)) console.error('warning: that key file is inside the current folder; keep signing keys out of any git repo.');
	const { privateKey, publicKey } = crypto.generateKeyPairSync('ed25519');
	fs.mkdirSync(path.dirname(out), { recursive: true, mode: 0o700 });
	fs.writeFileSync(out, privateKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });
	console.log(`key written to ${out} (private, mode 600)\npublic key: ${rawPub(publicKey)}\nKeep the file private. Anyone with it can sign as you.`);
}
const rawPub = (pub) => pub.export({ type: 'spki', format: 'der' }).subarray(-32).toString('hex');
export function tarFile(name, data) {
	const nb = Buffer.from(name); if (nb.length > 100) die(`path too long for a pack: ${name}`);
	const h = Buffer.alloc(512); nb.copy(h, 0);
	h.write('0000644\0', 100); h.write('0000000\0', 108); h.write('0000000\0', 116);
	h.write(data.length.toString(8).padStart(11, '0') + '\0', 124); h.write('00000000000\0', 136);
	h.write('        ', 148); h.write('0', 156); h.write('ustar  \0', 257);
	h.write(h.reduce((a, b) => a + b, 0).toString(8).padStart(6, '0') + '\0 ', 148);
	return Buffer.concat([h, data, Buffer.alloc((512 - (data.length % 512)) % 512)]);
}
const KINDS = { snippets: 'snippet', search_engines: 'search_engine', utilities: 'user_utility', scripts: 'script' };
const INTERPRETERS = { '.py': 'python3', '.sh': 'sh' };
function cmdPack(args) {
	const dir = args.find((a) => !a.startsWith('--') && args[args.indexOf(a) - 1] !== '--key' && args[args.indexOf(a) - 1] !== '--out' && args[args.indexOf(a) - 1] !== '--version' && args[args.indexOf(a) - 1] !== '--notes');
	if (!dir || !fs.existsSync(path.join(dir, 'bolt-app.json'))) die('usage: ./bolt-apps pack <app-folder> [--key file] [--out file.boltpack] [--version 1.0.0] [--notes "text"] [--personal] [--allow-live] [--allow-tier3]');
	const personal = args.includes('--personal'), allowLive = args.includes('--allow-live'), allowTier3 = args.includes('--allow-tier3'), packScripts = personal || allowTier3;
	const r = lintApp(dir, { personal, allowLive, allowTier3 }), errs = r.out.filter((x) => x.level === 'error');
	const HINT = 'The gallery takes tier 1 and 2 only. Use `pack --personal` to build a pack for your own use.';
	if (!packScripts && errs.some((e) => e.code === 'tier3_not_accepted' || e.code === 'unknown_file') && (() => { const pl = lintApp(dir, { personal: true }); return pl.tier >= 3 && pl.out.every((x) => x.level !== 'error'); })()) {
		die('this app runs programs or reaches the network (tier 3), so it cannot go to the gallery. To build a pack for your own use, add --personal:\n  ./bolt-apps pack ' + dir + ' --personal\n' + HINT, 1);
	}
	if (errs.length) {
		errs.forEach((e) => console.error(`  ${e.code}: ${e.message} (${e.path})`));
		const tier3 = !packScripts && (errs.some((e) => e.code === 'tier3_not_accepted') || fs.existsSync(path.join(dir, 'scripts')));
		die(`fix the findings above first (./bolt-apps lint ${personal ? '--personal ' : allowTier3 ? '--allow-tier3 ' : ''}shows them)` + (tier3 ? '\n' + HINT : ''), 1);
	}
	let packWarnings = [];
	if (packScripts) { // never write a pack that verify would refuse
		const vf = []; for (const [folder, names] of Object.entries(r.files)) for (const n of names) if (KINDS[folder]) vf.push({ path: `${folder}/${n}`, kind: KINDS[folder], content: folder === 'scripts' ? readScript(dir, n, r.app.id) : fs.readFileSync(path.join(dir, folder, n)) });
		const cm = checkManifests(vf, { platforms: r.app.platforms, appId: r.app.id, minBolt: r.app.min_bolt_version, minBoltKnown: true }); packWarnings = cm.findings.filter((x) => x.level === 'warning' && x.code !== 'script_mentions'); const bad = cm.findings.filter((x) => x.level === 'error');
		if (bad.length) { bad.forEach((e) => console.error(`  ${e.code}: ${e.message} (${e.file}${e.line ? ':' + e.line : ''})\n    fix: ${e.fix}`)); die('fix the findings above first (./bolt-apps verify shows them)', 1); }
	}
	const keyFile = flag(args, '--key', DEFAULT_KEY);
	if (!fs.existsSync(keyFile)) die(`no signing key at ${keyFile}. Make one with: ./bolt-apps keygen`);
	const priv = crypto.createPrivateKey(rd(keyFile)), pub = rawPub(crypto.createPublicKey(priv));
	const manifests = new Map();
	for (const [folder, names] of Object.entries(r.files)) for (const n of names) manifests.set(`${folder}/${n}`, folder === 'scripts' ? readScript(dir, n, r.app.id) : fs.readFileSync(path.join(dir, folder, n)));
	const app = r.app, version = flag(args, '--version', '1.0.0');
	{ const vp = versionProblem(version); if (vp) die(vp + '. Example: --version 1.0.1', 1); }
	const entries = [...manifests].sort(([a], [b]) => (a < b ? -1 : 1)).map(([p, c]) => {
		const kind = KINDS[p.split('/')[0]], e = { path: `manifests/${p}`, kind, id: kind === 'script' ? p.replace(/^scripts\//, '') : path.basename(p).replace(/\.[^.]+$/, ''), sha256: sha(c), requires_min_schema: 1 };
		if (kind === 'script' && INTERPRETERS[path.extname(p)]) e.interpreter = INTERPRETERS[path.extname(p)];
		return e;
	});
	const candidateListing = packScripts ? { ...app, tier: r.tier, permissions: listingPermissions(r.perms) } : app;
	const listingErrs = listingProblems(candidateListing, entries);
	const onlyMissingTestsOnPersonal = packScripts && listingErrs.length > 0 && listingErrs.every((e) => e === 'listing must carry at least one checker test');
	if (listingErrs.length && !onlyMissingTestsOnPersonal) {
		listingErrs.forEach((e) => console.error(`  listing_invalid: ${e} (bolt-app.json)`));
		die('fix the Bolt Apps listing errors above before packing', 1);
	}
	// Omit bundle.json.listing when older Boltex (<=1.0.11) would reject v2 permissions or tier-3 empty tests,
	// or when a personal tier-3 pack (such as http_local) carries no inline checker tests.
	const legacyErrs = legacyListingProblems(candidateListing, entries);
	const embedListing = !onlyMissingTestsOnPersonal && (legacyErrs.length === 0 || (!packScripts && !allowLive));
	const meta = {
		schema_version: 1, bundle_version: version, signed_by: app.author.name, signed_at: new Date().toISOString().replace(/\.\d+Z$/, 'Z'),
		min_bolt_api_version: '0.1.0', ...(app.min_bolt_version ? { min_bolt_version: app.min_bolt_version } : {}), content_sha256: contentHash(manifests), manifest_count: manifests.size, entries, release_notes: flag(args, '--notes', ''),
		bundle_kind: 'util_pack', pack: { pack_id: app.id, name: app.title, description: app.summary || undefined, author: { name: app.author.name, kind: 'user' } },
		risk: { level: r.tier >= 3 ? 'high' : r.tier >= 2 ? 'medium' : 'low', reasons: r.tier >= 3 ? ['Can act outside Bolt'] : r.tier >= 2 ? ['Runs a launcher transform on what you paste'] : [] },
		signer_pubkey: pub, ...(embedListing ? { listing: candidateListing } : {}),
	};
	const bundle = Buffer.from(JSON.stringify(meta, null, 2)), sig = crypto.sign(null, bundle, priv);
	const parts = [tarFile('bundle.json', bundle), tarFile('signature.bin', sig), ...[...manifests].sort(([a], [b]) => (a < b ? -1 : 1)).map(([p, c]) => tarFile(`manifests/${p}`, c)), Buffer.alloc(1024)];
	// A pack written inside the app folder would be read as an unknown file by the next pack (unknown_file). With no --out the pack goes
	// to the current folder, unless that is the app folder or inside it, and then to the folder's parent.
	const appAbs = path.resolve(dir), inApp = (f) => path.resolve(f) === appAbs || path.resolve(f).startsWith(appAbs + path.sep);
	const outFlag = flag(args, '--out', null), out = outFlag || path.join(inApp(process.cwd()) ? path.dirname(appAbs) : process.cwd(), `${app.id}.boltpack`), gz = zlib.gzipSync(Buffer.concat(parts), { level: 9 });
	if (gz.length > PACK_MAX_BYTES) die('pack is over the 50 MB limit', 1);
	fs.writeFileSync(out, gz);
	if (outFlag && inApp(outFlag)) console.error(`warning: ${out} is inside the app folder. bolt-apps ignores *.boltpack files there, but keep packs outside the folder (for example --out ../${app.id}-${version}.boltpack).`);
	console.log(`packed ${out} (${manifests.size} file${manifests.size === 1 ? '' : 's'}, tier ${r.tier}, signed with key ${pub.slice(0, 16)}...)`);
	const skipped = [...manifests.keys()].filter((p) => /^(snippets|search_engines)\//.test(p));
	if (skipped.length) console.log(`note: dropping a pack on the launcher installs User Apps and scripts only; Bolt skips ${skipped.join(', ')}.`);
	for (const w of r.out.filter((x) => x.level === 'warning')) console.log(`warning ${w.code}: ${w.message} (${w.path})`);
	for (const w of packWarnings) console.log(`warning ${w.code}: ${w.message} (${w.file})`);
	// The launcher maps "is already installed" to same_or_older_version: Bolt refuses a pack whose bundle_version is not newer than the installed one
	console.log(`\nversion ${version}: Bolt refuses to install a pack whose version is the same as, or older than, the one already installed (same_or_older_version). If you installed an earlier build of ${app.id}, rebuild with a higher number: bump --version (for example --version ${bump(version)}).`);
	if (personal) {
		console.log(`\nThis app is for your own use. What it can do:`);
		for (const x of r.perms) console.log(`  - ${plainPermission(x)}`);
		for (const a of r.assessed) for (const why of a.reasons) console.log(`  - ${why}`);
		for (const sc of r.files.scripts || []) console.log(INTERPRETERS[path.extname(sc)] ? `  - it includes a script (${sc}) that runs on your computer` : `  - it includes a data file (${sc}) that the app reads; it does not run`);
		console.log(`\nBolt will show these same facts and ask whoever installs it to confirm, because the pack is signed only by you. Anyone you give it to must trust you.\nTo install: drop ${out} on the Bolt launcher or on Bolt Apps (not Admin settings, which takes only Sparcle-signed bundles).\nOn a device whose company policy allows only approved apps, Bolt refuses it.`);
	} else console.log('to install: drop it on the Bolt launcher. Bolt shows a review card, then asks again because it is self-signed.');
}
// Pack text is untrusted: show control, format and bidi characters as \\uXXXX so a pack cannot move the cursor or forge lines.
export const esc = (v) => String(v).replace(/[\u0000-\u001f\u007f-\u009f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
function cmdVerify(args) {
	const json = args.includes('--json'), f = args.find((x) => !x.startsWith('--'));
	if (!f || !fs.existsSync(f)) die('usage: ./bolt-apps verify <app-folder | file.boltpack> [--json]');
	const scriptLabel = (x) => x.path.replace(/^scripts\//, '');
	let findings = [], confirm = null, kind;
	if (fs.statSync(f).isDirectory()) {
		kind = 'app';
		const r = lintApp(f, { personal: true });
		findings = r.out.filter((x) => !(x.code === 'field_missing' && /^(id|runtime) is required$/.test(x.message)) && !ASSESS_CODES.has(x.code) && !['script_missing', 'script_unused', 'script_too_large', 'helper_not_hashed', 'yaml_escape', 'yaml_unreadable_here', 'script_not_namespaced', 'description_chip_mismatch', 'chip_not_id', 'yaml_key_unknown', 'yaml_admin_only_key'].includes(x.code)).map((x) => ({ level: x.level, code: x.code, message: x.message, file: x.path, ...(x.line ? { line: x.line } : {}), fix: FIXES[x.code] || x.message }));
		if (r.app) {
			const files = [];
			for (const [folder, names] of Object.entries(r.files)) for (const n of names) if (KINDS[folder]) files.push({ path: `${folder}/${n}`, kind: KINDS[folder], content: folder === 'scripts' ? readScript(f, n, r.app.id) : fs.readFileSync(path.join(f, folder, n)) });
			const c = checkManifests(files, { platforms: r.app.platforms, appId: r.app.id, minBolt: r.app.min_bolt_version, minBoltKnown: true }); findings.push(...c.findings);
			confirm = confirmPreview({ apps: c.apps, files, scriptsList: files.filter((x) => x.kind === 'script').map(scriptLabel), signer: 'not signed yet: ./bolt-apps pack signs it with your key', unknownAssess: c.unknownAssess });
		}
	} else {
		kind = 'pack';
		const r = readPack(f);
		if (!r.ok) findings.push({ level: 'error', code: r.code, message: r.reason, file: path.basename(f), fix: FIXES[r.code] });
		else {
			findings.push(...checkPackShape(r.meta, r.files, r.count));
			// Derive kind from actual manifest paths (never from bundle.json declared kind) so mislabeled or unlisted files are still assessed.
			const files = [...r.files.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
				.map(([rel, content]) => ({ path: rel, kind: kindForManifestPath(rel), content }))
				.filter((x) => x.kind === 'user_utility' || x.kind === 'script');
			const minBolt = (r.meta.listing && typeof r.meta.listing === 'object' ? r.meta.listing.min_bolt_version : undefined) || (typeof r.meta.min_bolt_version === 'string' ? r.meta.min_bolt_version : undefined);
			const c = checkManifests(files, { platformsUnknown: true, minBoltKnown: false, minBolt, appId: r.meta.pack?.pack_id }); findings.push(...c.findings);   // a pack does not record platforms, so a missing OS command is not reported here
			confirm = confirmPreview({ apps: c.apps, files, scriptsList: files.filter((x) => x.kind === 'script').map(scriptLabel), signer: `self-signed by key ${r.meta.signer_pubkey}; identity is not verified`, unknownAssess: c.unknownAssess });
			if (r.meta.listing !== undefined) {
				for (const msg of listingMismatchProblems(r.meta.listing, confirm)) {
					if (!findings.some((x) => x.code === 'listing_invalid' && x.message === msg)) {
						findings.push({ level: 'error', code: 'listing_invalid', message: msg, file: 'bundle.json', fix: FIXES.listing_invalid });
					}
				}
			}
		}
	}
	const ok = !findings.some((x) => x.level === 'error');
	if (json) console.log(JSON.stringify({ ok, kind, findings: findings.map((x) => ({ ...x, path: x.file })), confirm }, null, 2));   // path as lint --json has it; file stays
	else {
		for (const x of findings) console.log(`${x.level.toUpperCase().padEnd(7)} ${esc(x.code)}  ${esc(x.file || '')}${x.line ? ':' + x.line : ''}\n        ${esc(x.message)}\n        fix: ${esc(x.fix)}`);
		if (confirm) {
			console.log(`\nEstimate, Bolt checks again at install (it may rate the app higher):\n  tier ${confirm.tier}, risk ${confirm.risk}\n  signer: ${esc(confirm.signer)}`);
			if (confirm.tier === 'unknown') console.log('  unable to assess: see yaml_unreadable_here above; treat it as high risk until fixed');
			for (const p of confirm.permissions) console.log(`  can: ${esc(p.text)}`);
			for (const x of confirm.reasons) console.log(`  because: ${esc(x)}`);
			console.log(`  files: ${confirm.files.map((x) => esc(x.path)).join(', ')}\n  ${esc(confirm.note)}`);
		}
		console.log(ok ? (kind === 'pack' ? 'valid, self-signed\nThis proves the files were not changed after signing. It does not prove who signed them. Bolt parses every app file again at install.' : 'no known install problems found. Bolt parses every app file again at install.') : `NOT VALID: ${findings.filter((x) => x.level === 'error').length} problem(s) Bolt would refuse, that would stop the app loading, or that this tool cannot assess`);
	}
	process.exit(ok ? 0 : 1);
}

// ---------- main ----------
const HELP = `bolt-apps: author toolkit for Bolt Apps

  new <template> <id> [--dir .] [--author "Your name"] [--full]   copy a template (new --list shows them): renamed, check passes, next steps printed; the app keeps no engine copy (the pack carries it); --full keeps a private copy you can run by hand
  new <id> [--type snippet|search|transform|recognizer]   start a gallery app from a small template
  run <app-folder> [view [word]] [--sample|--live] [--json]  run the app as Bolt would and show the rows (the debug loop)
  regen <app-folder>                                      write utilities/<id>.yaml from an engine app's config (after editing config.json)
  upgrade-kit <app-folder>|--all [--dry-run]                       move an app with a private engine copy to the thin entry (refuses an edited engine); --all converts every example
  migrate <app-folder> [--dry-run]                        move an app off deprecated keys (none are deprecated in 184: it says so and writes nothing)
  ship <app-folder>                                       lint, check, pack, verify with the next version picked; prints how to install
  doctor [app-folder]                                     check node, python, your key, folders and what would block an install
  lint [path] [--personal] [--allow-live] [--allow-tier3] [--json]   offline shape checks (--personal: tier 3 for your own use; --allow-live: declarative runtime: live; --allow-tier3: reviewed tier 3 gallery lane)
  check <app-folder> [--os macos|linux|windows] [--case text] [--shared] [--update-golden] [--json]
                                                          run a script app's check.json cases against stubbed commands and goldens
  kit vendor [--flat] <app-folder>                        copy the current bolt_app_kit into an app with a check.json
  kit export-shared <empty-folder> [--source-sha <sha>]   write the one read-only kit folder Bolt ships (manifest.json, bolt_app_kit.py, LICENSE)
  keygen [--out file]                                     make your signing key (default ~/.bolt-apps/key.pem); run once before the first pack
  pack <app-folder> [--key file] [--out file] [--version X] [--notes text] [--personal] [--allow-live] [--allow-tier3]
                                                          build and self-sign a .boltpack (raise --version on every rebuild)
  verify <app-folder | file.boltpack> [--json]            the checks Bolt runs at install, offline, with the fix for each problem
  help, --help                                            this list
  --version                                               print the toolkit version

Docs: https://sparcle.app/docs/extend/`;
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url))) {
	const [cmd, ...rest] = process.argv.slice(2);
	const cmdCheck = async (args) => {
		const target = args.find((a, i) => !a.startsWith('--') && args[i - 1] !== '--os' && args[i - 1] !== '--case');
		let hasCheck = false;
		if (target) {
			try { fs.lstatSync(path.join(target, 'check.json')); hasCheck = true; }
			catch (e) { hasCheck = e.code !== 'ENOENT' && e.code !== 'ENOTDIR'; }  // only a missing file takes the non-script-app path
		}
		if (hasCheck) {
			const osi = args.indexOf('--os'), osArg = osi >= 0 ? args[osi + 1] : undefined;
			if (osi >= 0 && !OSES.includes(osArg)) die(`--os must be one of ${OSES.join(', ')}`);
			const ci = args.indexOf('--case'), json = args.includes('--json');
			const r = await checkApp(target, { os: osArg, only: ci >= 0 ? args[ci + 1] : undefined, updateGolden: args.includes('--update-golden'), shared: args.includes('--shared') });
			const load = r.findings.find((f) => f.code === 'load_error');
			const ok = reportOk(r);
			if (load && !json) die(load.message);
			console.log(json ? JSON.stringify({ ok, ...(load ? { error: load.message } : {}), ...r }, null, 2) : formatReport(r));
			process.exit(load ? 2 : ok ? 0 : 1);
		}
		if (!target) die('usage: ./bolt-apps check <app-folder>');
		const has = (sub) => fs.existsSync(path.join(target, sub));
		const yamls = (() => { try { return fs.readdirSync(path.join(target, 'utilities')).filter((f) => /\.ya?ml$/.test(f)); } catch { return []; } })();
		if (!fs.existsSync(target) || !(has('snippets') || has('search_engines') || yamls.length)) die(`no app found in ${target}: an app folder holds utilities/<id>.yaml`);
		die('check for snippets, search engines and transforms runs through Bolt\'s own engines and is not published yet. Use lint for offline shape checks; Bolt runs the tests when you add the app. Script apps (a check.json in the folder) run here: see kit/examples/system-glance.');
	};
	const cmdKit = (args) => {
		if (args[0] === 'export-shared' && args.includes('--help')) { console.log('usage: ./bolt-apps kit export-shared <empty-folder> [--source-sha <40 hex>]\nwrites manifest.json, bolt_app_kit.py and LICENSE: the one read-only kit folder Bolt ships'); return; }
		if (args[0] === 'export-shared') {
			const si = args.indexOf('--source-sha'), sha = si >= 0 ? args[si + 1] : undefined;
			const dir = args.slice(1).find((x, i, a) => !x.startsWith('--') && a[i - 1] !== '--source-sha');
			let r; try { r = exportShared(dir, { sourceSha: sha }); } catch (e) { die(e.message); }
			console.log(`exported the shared kit ${r.manifest.kit.version} (api ${r.manifest.kit.api}, sha256 ${r.manifest.kit.sha256.slice(0, 16)}...) to ${r.dir}: ${r.files.join(', ')}`);
			return;
		}
		const target = args.slice(1).find((x) => !x.startsWith('--'));
		if (args[0] !== 'vendor' || !target || !fs.existsSync(path.join(target, 'check.json'))) die('usage: ./bolt-apps kit vendor [--flat] <app-folder with check.json>');
		let dest, lock; try { ({ dest, lock } = vendorKit(target, { flat: args.includes('--flat') })); } catch (e) { die(e.message); }
		console.log(`vendored ${lock.name} ${lock.version} (sha256 ${lock.sha256.slice(0, 16)}...) into ${dest}`);
	};
	const cmds = { check: cmdCheck, kit: cmdKit, new: cmdNew, lint: cmdLint, keygen: cmdKeygen, pack: cmdPack, verify: cmdVerify, run: (a) => runApp(a), regen: (a) => regen(a), 'upgrade-kit': (a) => upgradeKit(a), migrate: (a) => cmdMigrate(a, die), ship: (a) => ship(a), doctor: (a) => doctor(a) };
	if (cmds[cmd]) await cmds[cmd](rest);
	else if (cmd === '--version' || cmd === 'version') console.log(versionText());
	else if (!cmd || cmd === 'help' || cmd === '--help') console.log(HELP);
	else die(`unknown command "${cmd}"\n\n${HELP}`);
}
