// ./bolt-apps verify: the checks Bolt runs when a pack is dropped, run offline before anything is installed.
// Rules come from schema/install-rules.json (a data mirror of the launcher's install rules). The YAML is read with plain text rules, not Bolt's parser, so a pass here means "none of the
// known ways to fail were found", and Bolt still parses the file itself. See docs/verify-rules.md.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { chipMismatch, assessYaml, plainPermission, listingPermissions, plainName, scriptRefs, dataFilesUsed, scanMentions, declaredHostsOf, escapeProblem, MAX_HASHED_FILE_BYTES } from './assess.mjs';
import { get, str, notYamlHint } from './yamlsubset.mjs';
import { isThinEntry } from './engine.mjs';
import { layoutProblems, namespaceProblems, RULES as BOLT_RULES } from './boltrules.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
export const RULES = JSON.parse(fs.readFileSync(path.join(here, '..', '..', 'schema', 'install-rules.json'), 'utf8'));
const R = RULES.contract, P = RULES.pack;
const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');

// Every code verify can emit, with the fix in plain words. A test keeps this table and the conformance cases equal.
export const FIXES = {
	pack_not_gzip_tar: 'The file is not a .boltpack. Build it again with: ./bolt-apps pack <folder> --personal',
	bundle_missing: 'The pack has no bundle.json. Build it again with ./bolt-apps pack.',
	bundle_not_json: 'bundle.json is damaged. Build the pack again with ./bolt-apps pack.',
	listing_invalid: 'The pack carries a Bolt Apps listing that Boltex refuses (for example empty tests or an unknown permission). Rebuild the pack with the current ./bolt-apps pack.',
	signature_missing: 'The pack is not signed. Build it with ./bolt-apps pack (run ./bolt-apps keygen once first).',
	signed_by_other_key: 'This pack carries no author key, so only Bolt can check it. Nothing to fix if Sparcle or your company signed it.',
	signature_mismatch: 'bundle.json was edited after signing. Build the pack again with ./bolt-apps pack; never edit a pack by hand.',
	content_hash_mismatch: 'Files inside the pack changed after signing. Change the app folder, then run ./bolt-apps pack again.',
	entry_hash_mismatch: 'A file in the pack does not match its signed hash. Build the pack again with ./bolt-apps pack.',
	bundle_schema_version: `bundle.json schema_version must be ${P.bundle_schema_version}. Build the pack with the current bolt-apps.`,
	too_many_files: `A pack may hold at most ${P.max_entries} files. Remove files you do not need.`,
	pack_too_large: 'The pack unpacks to more than 64 MB. Remove large files; an app is small text and scripts.',
	entry_outside_manifests: 'Every file Bolt installs must be listed under manifests/. Build the pack with ./bolt-apps pack instead of by hand.',
	entry_path_not_plain: 'Use only letters, digits, . _ and - in folder and file names (no spaces, no leading or trailing dot, no Windows device names such as CON or NUL, at most 128 characters per name). Rename the file.',
	entry_kind_skipped: 'Dropping a pack on the launcher installs User Apps and scripts only. Install snippets and search engines from Bolt Apps instead.',
	entry_kind_unknown: 'Bolt does not install this kind of file from a pack. Remove it from the app folder.',
	entry_kind_mismatch: 'Each entry kind in bundle.json must match its folder under manifests/ (utilities -> user_utility, scripts -> script, snippets -> snippet, search_engines -> search_engine). Rebuild the pack with ./bolt-apps pack.',
	entry_duplicate_path: 'bundle.json lists the same file path more than once. Rebuild the pack with ./bolt-apps pack.',
	file_not_listed: 'Every file under manifests/ must be listed in bundle.json entries. Rebuild the pack with ./bolt-apps pack.',
	script_not_namespaced: 'Rename the file to <app id>__<name> (for example pulse-feed__engine.py), and write the same name after {{scripts_dir}}/ in the app file. Every app shares one scripts folder, so a bare name like bolt_app_kit.py or config.json stops a second app installing. ./bolt-apps new does it for new apps. Apps built before this change: remove the old app in Bolt (Settings, User Apps, Remove), run ./bolt-apps new <template> <id>, then copy your own config.json and fixtures.json over the new ones and re-run ./bolt-apps check.',
	chip_not_id: 'Bolt only runs an app whose chip equals its id: the launcher looks apps up by id, so a different chip is offered in the launcher but never runs (an empty list, no error). Set chip to the id, in the app file (and in config.json if the app file is generated from it).',
	description_chip_mismatch: 'Change the description (or placeholder_examples) so the =word it tells the person to type is this app\'s chip, or remove the =word.',
	script_depth: 'Use at most 8 folder levels under scripts/.',
	script_path: 'Remove the . or .. part from the script path.',
	script_case_clash: 'Rename one of the two files so they differ by more than letter case.',
	utilities_case_clash: 'Rename one of the two app files so they differ by more than letter case (for example cve.yaml and cve-2.yaml): Bolt refuses a pack with two names that match once case is ignored.',
	manifest_count_mismatch: 'Rebuild the pack with ./bolt-apps pack. manifest_count in bundle.json must equal the number of files under manifests/.',
	script_file_folder: 'Rename the file or the folder so one name is not both.',
	unknown_field: 'Remove the field, or fix its spelling: the launcher refuses an app file with a field it does not know (it names the allowed fields).',
	missing_field: 'Add the required field named in the message.',
	bind_invalid: 'Fix the bind value as the message says (type, list or enum).',
	env_passthrough_max: 'List at most 16 names in env_passthrough.',
	env_name: 'Use an uppercase name of letters, digits and _.',
	env_secret_name: 'Remove it: keys belong in the keychain or ~/.config/<id>/.env, read inside the script.',
	env_not_allowed: 'Use only a variable on the launcher\'s benign list, or read the value another way.',
	timeout_default: 'Set bridge.timeout_seconds (1 to 60) so a slow app is not stopped at 10 seconds.',
	http_port: 'Use a port from 1 to 65535.',
	http_port_reserved: 'Pick a port outside 13017-13027 and 15432-15441.',
	http_parse: 'Use json, lines or raw.',
	action_id: 'Use a plain id of letters, digits, _ and -, not repeated.',
	action_kind: 'Use url, composer, utility or run.',
	action_field: 'Add the field this action kind needs.',
	action_primary: 'Mark at most one action primary.',
	action_icon: 'Use one of the 37 footer icon names the message lists.',
	action_label_reserved: 'Use a label that is not one of the launcher\'s reserved words.',
	action_url: 'Write a literal host after https://.',
	action_url_port: 'Use the https default port, or declare the site in bolt-app.json permissions as opens_links:host:port.',
	action_admin_only: 'Remove flow and confirm: they are for admin-provisioned apps.',
	input_type: 'Use text, textarea, number, date, select, toggle or secret (settings exclude secret; use toggle instead of boolean and vault_slots for secrets).',
	v2_field_invalid: 'Fix the Bolt Apps v2 field value as the message says (storage, vault_slots, settings, accepts, or capabilities).',
	bridge_cwd: 'Use home, or leave cwd out.',
	env_passthrough_duplicate: 'List each name once.',
	http_header: 'Use a letters, digits and - header name, and ${env:NAME} only for a benign-list name.',
	action_url_internal: 'Link to a public address, not a local or private one.',
	view_arg_index: 'Bind the view to an earlier query word (0 to 8).',
	script_name: 'Use only letters, digits, . _ and - in script names, with no leading or trailing dot. Rename the script.',
	script_missing: 'The app file runs a script that is not in the pack. Add the file to scripts/ or fix the name after {{scripts_dir}}/.',
	script_unused: 'No app file runs this script. Remove it or reference it as {{scripts_dir}}/<name> in the command.',
	script_no_shebang: 'The command runs the script directly but it does not start with #!. Put the interpreter in the command (python3 {{scripts_dir}}/x.py) or add a #! first line.',
	script_path_relative: 'Bolt runs the command in a fresh empty folder, so a relative path to a script finds nothing. Write the path as {{scripts_dir}}/<name>.',
	yaml_key_unknown: 'Bolt refuses a key it does not know and the app fails to load. Remove it or fix the spelling.',
	yaml_key_missing: 'Add this required key.',
	yaml_admin_only_key: 'This key is for company-managed apps only and Bolt refuses it in a user app. Remove it.',
	transform_step_unknown: 'Use a step name listed for transform.pipe in schema/user-app.schema.json: a plain name such as trim or lines, or a mapping with exactly one listed key such as { split: "," }. Only the name is checked here; Bolt checks the value.',
	transform_pipe_count: 'Give transform.pipe at least 1 step and no more than schema/user-app.schema.json allows; split a longer job into two apps.',
	recognize_patterns_count: 'Give recognize.patterns at least 1 entry and no more than schema/user-app.schema.json allows; merge patterns with | inside one regex.',
	recognize_regex_too_long: 'Shorten the regex to the length schema/user-app.schema.json allows, for example by splitting it into two patterns.',
	schema_version_unsupported: `Set schema_version to ${R.schema_versions.join(' or ')}.`,
	runtime_not_allowed: `Set runtime to one of: ${R.runtimes.join(', ')}.`,
	id_invalid: 'Use lowercase letters, digits and hyphens, starting with a letter or digit, at most 64 characters.',
	chip_invalid: 'The chip is the key typed after =. Use lowercase letters, digits and hyphens, at most 64 characters.',
	title_empty: 'Give the app a title.',
	emits_not_allowed: `Set emits to one of: ${R.emits.join(', ')} (Generic is the safe choice).`,
	widget_not_allowed: `Set presentation.widget to one of: ${R.widgets.join(', ')}.`,
	block_missing: 'The runtime needs its own block: bridge needs a bridge: block, http_local an http: block, transform a transform: block. Add it.',
	block_not_allowed: 'This runtime must not carry the other runtime\'s block. Remove it.',
	command_missing: 'bridge.command must give a command for at least one of macos, linux, windows.',
	command_not_argv: 'The command has an unbalanced quote or a trailing backslash. Balance the quotes.',
	command_shell_operator: 'Bolt runs the command as one program with arguments, not through a shell. Remove ; && || | ` $( > and < , and put multi-step logic in a script file the command calls.',
	command_placeholder_malformed: 'A {{variable}} is not closed or its name is wrong. Write it as {{name}} with two closing braces.',
	command_variable_in_quotes: 'Remove the quotes around the {{variable}}. Bolt quotes variables itself; your quotes become literal characters and break the path on macOS. Write: python3 {{scripts_dir}}/x.py',
	parse_not_allowed: `Set bridge.parse to one of: ${R.parse.join(', ')}.`,
	timeout_out_of_range: `Set bridge.timeout_seconds between ${R.timeout_seconds[0]} and ${R.timeout_seconds[1]}.`,
	env_inline_value: 'A bridge.env value must be exactly ${env:NAME} (the name of a variable you pass through). Inline values are not allowed.',
	args_from_unsupported: 'args[].from must be query.word(N), for example query.word(0).',
	http_host_not_loopback: `http.host must be one of: ${R.http_hosts.join(', ')}.`,
	http_method_not_allowed: `http.request.method must be one of: ${R.http_methods.join(', ')}.`,
	http_path_invalid: 'http.request.path must start with /.',
	action_not_allowed: `Set the action kind to one of: ${R.action_kinds.join(', ')}.`,
	app_file_name: 'Use only letters, digits, . _ and - in the file name. Rename the file.',
	unknown_file: 'Only bolt-app.json, README.md, snippets/, search_engines/, utilities/ and scripts/ are packed. Move or delete this.',
	listing_unreadable: 'Fix bolt-app.json so it is a JSON object.',
	field_missing: 'Add the missing field.',
	empty_app: 'Add at least one User App file in utilities/.',
	bad_json: 'Fix the JSON in this file.',
	permission_unknown: 'Remove or rename this permission.',
	yaml_unreadable_here: 'Write the file in plain YAML that this tool can read: unquoted top-level keys, one value per line, no anchors, aliases, tags or block scalars (| >), no escapes other than \\" and \\\\ in double quotes, no duplicate keys. Until then the tier and permissions below are unknown, not low.',
	pack_malformed: 'The archive is damaged or hand-made badly (bad file size or header). Build the pack again with ./bolt-apps pack.',
	views_too_many: 'Bolt allows at most 8 views including the overview, and refuses the whole file otherwise. Merge or drop views.',
	view_name_invalid: 'A view name is lowercase, starts with a letter, uses letters, digits, _ and -, at most 24 characters, and is not constructor or prototype. Rename it.',
	view_arg_missing: 'Add presentation.view_arg naming the arg whose value selects the view (for example view_arg: view).',
	view_arg_unknown: 'presentation.view_arg must name an entry in args. Fix the name or add the arg.',
	view_arg_not_query_word: 'Bind the view arg with from: "query.word(N)" (for example { name: view, from: "query.word(0)", default: overview }).',
	view_arg_lead_default: 'Give the arg bound to each query word before the view word a default that is a plain word such as overview or all (letters, digits, _ . -). A default like - makes every drill and Back row do nothing. Or bind the view to query.word(0).',
	view_arg_without_views: 'Add presentation.views, or remove presentation.view_arg.',
	yaml_escape: 'Bolt will not run a file with \\x, \\u or \\U escapes or a backslash before a line break. Write the character itself, or rephrase.',
	command_os_missing: 'Add a command for that system, or list only the systems the app supports under platforms in bolt-app.json. This is a warning: the app simply cannot run there.',
	right_widget_no_data: 'Use table, detail, cards or chart (image_grid for pictures). Bolt shows a plain "cannot show app data" message for image, color, weather, date and calc panes.',
	right_widget_kind_invalid: 'Use a right_widget kind and mode Bolt accepts: kinds card, map, markdown, entity_preview, chart, table, cards, detail, json_tree, diff, image_grid (and the data-less image, color, weather, date, calc); modes selected_row or list_data.',
	right_widget_bind_unread: 'Remove the bind key: the map, image, calc, color, weather and date panes read nothing from bind. For a chart, type is line, bar, sparkline, pie, donut or area.',
	bind_needs_newer_bolt: 'Set "min_bolt_version" in bolt-app.json to the version the finding names ("0.1.182" for the chart, heatmap, gauge and hero keys, "0.1.185" for a tabs pane) to confirm you give the pack only to people on that Bolt or newer, or remove the bind key. Bolt does not read that field and cannot hold the pack back; an older Bolt refuses the whole pack when one app uses a key or kind it does not know.',
	bind_too_many_refs: 'hero.src may join at most 16 {{ }} references; Bolt draws no picture past that. Use a smaller picture so it fits in 16 parts or fewer (kit.hero_fields refuses a bigger one).',
	hero_src_not_picture: 'Set hero.src to {{row.<field>}} joined from the row fields that hold the picture, or to a data:image URI. A pane never loads a web address.',
	run_action_template: 'Give the run action a fixed query_template with no {{ }} (for example refresh), or remove the action.',
	script_too_large: 'Bolt hashes a script only up to 2 MB and will not run an app that names a larger file. Keep scripts small; put big data outside the app.',
	helper_not_hashed: 'Name the file in the command (for example python3 {{scripts_dir}}/my-app__engine.py {{scripts_dir}}/my-app__config.json). Bolt\'s approval hash covers only the manifest and the scripts named as {{scripts_dir}}/<file>, so an unnamed helper can change without asking again.',
	pack_duplicate_entry: 'The archive lists the same file name twice. Build the pack again with ./bolt-apps pack.',
	live_transport_not_allowed: 'Set live.transport to one of: http, sse, ws, acp.',
	live_surface_not_allowed: 'Set live.surface to one of: card, chat, dashboard, channel.',
	live_endpoint_invalid: 'Use a public https:// or wss:// URL, or http:// or ws:// on loopback only (127.0.0.1, localhost, ::1), with no embedded credentials or private/metadata hosts.',
	live_port_reserved: 'Pick a live.endpoint port outside Bolt\'s reserved ports 13017-13027 and 15432-15441.',
	live_refresh_interval: 'Set live.refresh_interval_secs to a whole number from 5 to 3600.',
	live_method_not_allowed: 'Set live.method to GET or POST.',
	live_parse_not_allowed: 'Set live.parse to json, lines, or raw.',
	live_api_mode_not_allowed: 'Set live.api_mode to chat_completions, responses, json, or ws_rpc.',
	live_pii_floor_not_allowed: 'Set live.pii_floor to masked, strict, or unmasked.',
	live_spec_digest_invalid: 'Set live.spec_digest to a 64-character SHA-256 hex digest.',
	live_header: 'Use letters, digits, and - in live.headers names, ${env:NAME} only for a benign-list variable, and remove forbidden auth or hop-by-hop headers (use live.vault_item_hint for secrets).',
	live_scripts_not_allowed: 'Remove all files under scripts/ from a runtime: live pack; live apps run zero local scripts.',
	command_shell_eval: 'Do not invoke a shell (-c / /c / -Command) or inline script-eval placeholder; move multi-step logic into a script under scripts/ and run that directly.',
	args_default_shell_operator: 'Remove shell metacharacters from args[].default on runtime: bridge apps.',
};
const fixFor = (code) => FIXES[code] || 'See the message.';
const mk = (level, code, message, file, line) => ({ level, code, message, file, ...(line ? { line } : {}), fix: fixFor(code) });

const POSIX_SHELLS = new Set(['sh', 'bash', 'zsh', 'dash', 'ksh', 'ash', 'fish', 'csh', 'tcsh', 'mksh']);
const POSIX_VALUE_OPTS = new Set(['-o', '+o', '--rcfile', '--init-file', '--debug-output']);
const FISH_VALUE_OPTS = new Set(['-o', '-C', '--init-command', '--debug', '--debug-output', '--features']);
const PY_LONG_VALUE_OPTS = new Set([]);
const PY_SHORT_VALUE_CHARS = 'WXQm';
const NODE_LONG_VALUE_OPTS = new Set(['--require', '--import', '--loader', '--experimental-loader', '--conditions', '--input-type', '--env-file', '--env-file-if-exists', '--title']);
const NODE_SHORT_VALUE_CHARS = 'rC';
const PERL_LONG_VALUE_OPTS = new Set([]);
const PERL_SHORT_VALUE_CHARS = 'IMm';
const PERL_SHORT_ATTACHED_ONLY_CHARS = 'FDiCx';
const RUBY_LONG_VALUE_OPTS = new Set(['--encoding', '--external-encoding', '--internal-encoding']);
const RUBY_SHORT_VALUE_CHARS = 'IrCEK';
const PHP_LONG_VALUE_OPTS = new Set([]);
const PHP_SHORT_VALUE_CHARS = 'dcBRFEStz';

function interpKind(prog) {
	if (/^python(\d+(\.\d+)*)?$/.test(prog)) return 'python';
	if (/^node(js)?(\d+(\.\d+)*)?$/.test(prog)) return 'node';
	if (/^perl(\d+(\.\d+)*)?$/.test(prog)) return 'perl';
	if (/^ruby(\d+(\.\d+)*)?$/.test(prog)) return 'ruby';
	if (/^php(\d+(\.\d+)*)?$/.test(prog)) return 'php';
	return null;
}

function splitArgv(cmd) {
	const out = [];
	let cur = '', q = null, bs = false, inTok = false;
	for (let i = 0; i < cmd.length; i++) {
		const c = cmd[i];
		if (bs) {
			bs = false;
			if (c === '\n') continue; // POSIX line continuation: discard backslash + newline
			if (q === '"' && !'"\\$`'.includes(c)) cur += '\\' + c;
			else cur += c;
			inTok = true;
			continue;
		}
		if (c === '\\' && q !== "'") { bs = true; continue; }
		if (q) { if (c === q) q = null; else cur += c; continue; }
		if (c === '"' || c === "'") { q = c; inTok = true; continue; }
		if (/\s/.test(c)) { if (inTok) { out.push(cur); cur = ''; inTok = false; } continue; }
		cur += c; inTok = true;
	}
	if (q || bs) return null;
	if (inTok) out.push(cur);
	return out;
}
function progBase(tok) {
	const b = String(tok || '').replace(/^.*[/\\]/, '').toLowerCase();
	return b.replace(/\.(exe|cmd|bat)$/, '');
}
function isPowerShellEvalFlag(tok) {
	const lo = tok.toLowerCase();
	if (!lo.startsWith('-') && !lo.startsWith('/')) return false;
	const name = lo.slice(1);
	if (!name) return false;
	// Exclude -con* / -conf* so -ConfigurationName is never falsely rejected.
	if (name.startsWith('con')) return false;
	if (name === 'c' || name === 'co' || ('command'.startsWith(name) && name.length >= 2)) return true;
	if (name === 'cwa' || ('commandwithargs'.startsWith(name) && name.length >= 8)) return true;
	if (name === 'e' || name === 'ec' || ('encodedcommand'.startsWith(name) && name.length >= 2)) return true;
	return false;
}
function isPowerShellFileFlag(tok) {
	const lo = tok.toLowerCase();
	if (!lo.startsWith('-') && !lo.startsWith('/')) return false;
	const name = lo.slice(1);
	return name.length >= 1 && 'file'.startsWith(name);
}
const PWSH_VALUE_OPTS = [
	['configurationname', 3],
	['configurationfile', 14],
	['custompipename', 2],
	['executionpolicy', 2],
	['inputformat', 2],
	['outputformat', 2],
	['settingsfile', 2],
	['windowstyle', 1],
	['workingdirectory', 2],
	['version', 1],
];
function isPowerShellValueOpt(tok) {
	const lo = tok.toLowerCase();
	if (!lo.startsWith('-') && !lo.startsWith('/')) return false;
	const name = lo.slice(1);
	if (!name) return false;
	if (name === 'ep' || name === 'ex' || name === 'if' || name === 'of' || name === 'wd' || name === 'ws') return true;
	return PWSH_VALUE_OPTS.some(([full, minLen]) => name.length >= minLen && full.startsWith(name));
}
function hasPlaceholderAfter(rest, startIdx) {
	for (let k = startIdx; k < rest.length; k++) if (rest[k].includes('{{')) return true;
	return false;
}
function shellEvalProblem(f, argv) {
	if (!argv || !argv.length) return null;
	// Unwrap env and busybox in a single loop (handles busybox env sh -c, env busybox sh -c, env -S ...).
	const queue = [...argv];
	let steps = 0;
	const bumpStep = () => {
		if (++steps > 16) return ['command_shell_eval', `${f} stacks too many env/busybox wrappers`];
		return null;
	};
	const spliceEnvSplit = (flagLabel, val) => {
		const err = bumpStep();
		if (err) return err;
		if (val === undefined) return ['command_shell_eval', `${f} invokes env ${flagLabel} without an argument`];
		const inner = splitArgv(val);
		if (!inner || !inner.length) return ['command_shell_eval', `${f} invokes env ${flagLabel} with an unparseable command string`];
		queue.unshift(...inner);
		return null;
	};
	while (queue.length) {
		const p = progBase(queue[0]);
		if (p === 'busybox') {
			const err = bumpStep();
			if (err) return err;
			queue.shift();
			continue;
		}
		if (p === 'env') {
			const err = bumpStep();
			if (err) return err;
			queue.shift();
			while (queue.length) {
				const t = queue[0];
				if (t === '--') { queue.shift(); break; }
				if (t === '-S' || t === '--split-string') {
					queue.shift();
					const val = queue.shift();
					const sErr = spliceEnvSplit(t, val);
					if (sErr) return sErr;
					continue; // stay inside env-option loop so leading FOO=1 / -i / -u FOO inside -S are consumed
				}
				if (t.startsWith('--split-string=')) {
					queue.shift();
					const sErr = spliceEnvSplit('--split-string', t.slice('--split-string='.length));
					if (sErr) return sErr;
					continue;
				}
				if (t === '-u' || t === '-C' || t === '-a' || t === '-P' || t === '--unset' || t === '--chdir' || t === '--argv0') {
					queue.shift(); queue.shift(); continue;
				}
				if (/^--(?:unset|chdir|argv0)=/.test(t) || /^[A-Za-z_][A-Za-z0-9_]*=/.test(t)) {
					queue.shift(); continue;
				}
				if (t.startsWith('-') && t.length > 1 && !t.startsWith('--')) {
					const flags = t.slice(1);
					queue.shift();
					let handled = false;
					for (let k = 0; k < flags.length; k++) {
						const ch = flags[k];
						if (ch === 'S') {
							const inline = flags.slice(k + 1);
							const val = inline || queue.shift();
							const sErr = spliceEnvSplit(t, val);
							if (sErr) return sErr;
							handled = true;
							break;
						}
						if ('uCaP'.includes(ch)) {
							// Rest of cluster is this option's attached argument; otherwise consume next argv token.
							if (k === flags.length - 1) queue.shift();
							handled = true;
							break;
						}
					}
					void handled;
					continue;
				}
				if (t.startsWith('-')) { queue.shift(); continue; }
				break;
			}
			continue;
		}
		break;
	}
	if (!queue.length) return null;
	const prog = progBase(queue[0]);
	const rest = queue.slice(1);
	if (POSIX_SHELLS.has(prog)) {
		const valOpts = prog === 'fish' ? FISH_VALUE_OPTS : POSIX_VALUE_OPTS;
		for (let j = 0; j < rest.length; j++) {
			const t = rest[j];
			if (t === '--') break;
			if (prog === 'fish' && (t === '--command' || t.startsWith('--command='))) {
				return ['command_shell_eval', `${f} invokes fish ${t}; Bolt runs one program without a shell`];
			}
			if (valOpts.has(t)) { j++; continue; }
			if (t === '-' || (!t.startsWith('-') && !t.startsWith('+'))) break; // first positional script operand
			if (t.startsWith('--')) continue;
			if (/^-[A-Za-z]*c[A-Za-z]*$/.test(t)) {
				return ['command_shell_eval', `${f} invokes ${prog} ${t}; Bolt runs one program without a shell`];
			}
		}
	} else if (prog === 'cmd') {
		for (const t of rest) {
			if (/^([/-][sqdau])*([/-][ckr])/i.test(t)) {
				return ['command_shell_eval', `${f} invokes cmd ${t}; Bolt runs one program without a shell`];
			}
		}
	} else if (prog === 'powershell' || prog === 'pwsh') {
		for (let j = 0; j < rest.length; j++) {
			const t = rest[j];
			if (isPowerShellFileFlag(t)) break; // everything after -File <path> goes to the script
			if (isPowerShellEvalFlag(t)) {
				return ['command_shell_eval', `${f} invokes ${prog} ${t}; Bolt runs one program without a shell`];
			}
			if (isPowerShellValueOpt(t)) { j++; continue; }
		}
	} else {
		const kind = interpKind(prog);
		if (kind) {
			const longValOpts = kind === 'python' ? PY_LONG_VALUE_OPTS : kind === 'node' ? NODE_LONG_VALUE_OPTS : kind === 'perl' ? PERL_LONG_VALUE_OPTS : kind === 'ruby' ? RUBY_LONG_VALUE_OPTS : PHP_LONG_VALUE_OPTS;
			const shortValChars = kind === 'python' ? PY_SHORT_VALUE_CHARS : kind === 'node' ? NODE_SHORT_VALUE_CHARS : kind === 'perl' ? PERL_SHORT_VALUE_CHARS : kind === 'ruby' ? RUBY_SHORT_VALUE_CHARS : PHP_SHORT_VALUE_CHARS;
			const shortAttachedOnlyChars = kind === 'perl' ? PERL_SHORT_ATTACHED_ONLY_CHARS : '';
			const evalChars = kind === 'python' ? 'c' : kind === 'node' ? 'ep' : kind === 'perl' ? 'eE' : kind === 'ruby' ? 'e' : 'r';
			for (let j = 0; j < rest.length; j++) {
				const t = rest[j];
				if (t === '--') break;
				if (kind === 'node') {
					if (t === '--eval' || t === '--print') {
						if (hasPlaceholderAfter(rest, j + 1)) {
							return ['command_shell_eval', `${f} invokes ${prog} ${t} with a placeholder; move logic into a script under scripts/`];
						}
						break;
					}
					if (t.startsWith('--eval=') || t.startsWith('--print=')) {
						if (t.includes('{{') || hasPlaceholderAfter(rest, j + 1)) {
							return ['command_shell_eval', `${f} invokes ${prog} ${t} with a placeholder; move logic into a script under scripts/`];
						}
						break;
					}
				}
				if (t.startsWith('--')) {
					if (longValOpts.has(t)) j++;
					continue;
				}
				if (t === '-' || !t.startsWith('-')) break; // first positional script operand
				// Walk short-flag cluster left-to-right; stop at first eval char or first value-taking char.
				const flags = t.slice(1);
				let stopAll = false;
				let consumeNext = false;
				for (let k = 0; k < flags.length; k++) {
					const ch = flags[k];
					if (evalChars.includes(ch)) {
						const attached = k < flags.length - 1;
						if ((attached && t.includes('{{')) || hasPlaceholderAfter(rest, j + 1)) {
							return ['command_shell_eval', `${f} invokes ${prog} ${t} with a placeholder; move logic into a script under scripts/`];
						}
						stopAll = true;
						break;
					}
					if (shortValChars.includes(ch)) {
						if (kind === 'python' && ch === 'm') {
							stopAll = true; // python -m <module> ends interpreter option parsing
						} else if (k === flags.length - 1) {
							consumeNext = true;
						}
						break;
					}
					if (shortAttachedOnlyChars.includes(ch)) {
						// Optional attached argument only (e.g. perl -i[ext], -D[flags], -F[pat]): never consumes next argv token.
						break;
					}
				}
				if (stopAll) break;
				if (consumeNext) j++;
			}
		}
	}
	return null;
}

const stripPlaceholders = (cmd) => { let out = '', rest = cmd; for (;;) { const i = rest.indexOf('{{'); if (i < 0) return out + rest; out += rest.slice(0, i); const j = rest.indexOf('}}', i + 2); if (j < 0) return out; rest = rest.slice(j + 2); } };
// Port of the launcher validate_command_placeholders and validate_argv_template. Returns [code, message] or null.
export function commandProblem(os, cmd) {
	const f = `bridge.command.${os}`;
	if (!cmd.trim()) return ['command_missing', `${f} must be non-empty`];
	const argv = splitArgv(cmd);
	if (!argv) return ['command_not_argv', `${f} is not argv-splittable (unbalanced quote or trailing backslash)`];
	const audited = stripPlaceholders(cmd);
	for (const n of R.forbidden_shell) if (audited.includes(n)) return ['command_shell_operator', `${f} contains the shell character ${n}; Bolt runs one program, not a shell`];
	const evalProb = shellEvalProblem(f, argv);
	if (evalProb) return evalProb;
	let inS = false, inD = false;
	for (let i = 0; i < cmd.length; i++) {
		const c = cmd[i];
		if (c === '{' && cmd[i + 1] === '{') {
			const close = cmd.indexOf('}}', i + 2);
			if (close < 0) return ['command_placeholder_malformed', `${f} has an unterminated {{ (missing }})`];
			const inner = cmd.slice(i + 2, close).trim();
			const pipeIdx = inner.indexOf('|');
			const name = (pipeIdx < 0 ? inner : inner.slice(0, pipeIdx)).trim();
			if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) return ['command_placeholder_malformed', `${f} has a malformed variable {{${inner}}} (check for a missing brace, such as {{scripts_dir} instead of {{scripts_dir}})`];
			if (pipeIdx >= 0) {
				const filter = inner.slice(pipeIdx + 1);
				for (const n of R.forbidden_shell) if (filter.includes(n)) return ['command_shell_operator', `${f} contains the shell character ${n} inside placeholder filter {{${inner}}}; Bolt runs one program, not a shell`];
			}
			if (inS || inD) return ['command_variable_in_quotes', `${f} puts {{${name}}} inside ${inS ? 'single' : 'double'} quotes; Bolt quotes variables itself`];
			i = close + 1; continue;
		}
		if (c === "'" && !inD) inS = !inS; else if (c === '"' && !inS) inD = !inD;
		else if (c === '\\' && !inS && /["'\\]/.test(cmd[i + 1] || '')) i++;
	}
	return null;
}

// The app file's top-level keys: one Bolt does not know, or one only company-managed apps may use, makes Bolt refuse the whole file. lint --personal runs it too.
export function topLevelKeyProblems(root) {
	const out = [];
	for (const e of root && root.t === 'm' ? root.entries : []) {
		if (!R.top_level_keys.includes(e.key)) out.push({ code: 'yaml_key_unknown', message: `unknown key "${e.key}"; Bolt refuses the whole file`, line: e.line });
		else if (R.admin_only_keys.includes(e.key)) out.push({ code: 'yaml_admin_only_key', message: `"${e.key}" is for company-managed apps and is not allowed in a user app`, line: e.line });
	}
	return out;
}

// files: [{ path: 'utilities/x.yaml' | 'scripts/x.py', kind, content: Buffer }]
export function checkManifests(files, opts = {}) {
	const findings = [], apps = [], add = (...a) => findings.push(mk(...a));
	const scripts = new Map(files.filter((f) => f.kind === 'script').map((f) => [f.path.replace(/^scripts\//, ''), f.content]));   // keyed by the path under scripts/, so two files with one name cannot shadow each other
	const used = new Set();
	let unknownAssess = false;
	for (const lp of layoutProblems([...files.filter((x) => x.kind === 'script').map((x) => x.path.replace(/^scripts\//, ''))])) add('error', lp.code, lp.message, 'scripts');
	for (const np of namespaceProblems(files.filter((x) => x.kind === 'script').map((x) => x.path.replace(/^scripts\//, '')), opts.appId)) add('error', np.code, np.message, `scripts/${np.file}`);
	for (const f of files.filter((x) => x.kind === 'script')) {
		const rel = f.path.replace(/^scripts\//, '');
		if (!rel.split('/').every(plainName)) add('error', 'script_name', `script name "${rel.slice(0, 60)}" ${rel.split('/').some((s) => s.length > 128) ? 'is longer than 128 characters (Bolt allows 128 per name, and every file starts with <app id>__, which counts)' : 'has characters or a shape Bolt refuses'}`, f.path);
	}
	for (const f of files.filter((x) => x.kind === 'user_utility')) {
		const y = f.content.toString('utf8'), file = f.path;
		const esc_ = escapeProblem(y); if (esc_) add('error', esc_.code, esc_.message, file, 1);
		const a = assessYaml(y, path.basename(file).replace(/\.[^.]+$/, ''), { platforms: opts.platforms, platformsUnknown: opts.platformsUnknown, pack: true, minBolt: opts.minBolt, minBoltKnown: opts.minBoltKnown }); apps.push({ ...a, file });
		for (const r of a.refs) used.add(r);
		if (a.unknown) { add('error', 'yaml_unreadable_here', `this tool cannot interpret ${a.why}; Bolt may read it differently. ${notYamlHint(y, files.some((x) => x.kind === 'script' && /__engine\.py$/.test(x.path) && isThinEntry(x.content.toString('utf8').slice(0, 8000))))}`.trim(), file, 1); unknownAssess = true; continue; }
		const root = a.tree, E = (code, msg, line) => add('error', code, msg, file, line || 1);
		{ const cm = chipMismatch(root); if (cm) add('warning', 'description_chip_mismatch', `the description or placeholder says to type ${cm.wrong.join(', ')}, but this app's chip is =${cm.chip}. A copied template keeps its old words`, file, 1); }
		const val = (m, k) => get(m, k)?.value, S = (m, k) => str(val(m, k)), ln = (m, k, d) => get(m, k)?.line ?? d;
		{ const cid = S(root, 'id'), cch = S(root, 'chip'); if (cid && cch && /^[a-z0-9][a-z0-9-]{0,63}$/.test(cch) && /^[a-z0-9][a-z0-9-]{0,63}$/.test(cid.trim()) && cid.trim() !== cch.trim()) E('chip_not_id', `chip "${cch}" is not the id "${cid}". Bolt only runs an app whose chip equals its id: set chip to ${cid}`, ln(root, 'chip')); }
		for (const pr of topLevelKeyProblems(root)) E(pr.code, pr.message, pr.line);
		for (const k of R.required_keys) if (!get(root, k)) E('yaml_key_missing', `missing required key "${k}"`, 1);
		if (get(root, 'schema_version') && !R.schema_versions.includes(Number(S(root, 'schema_version')))) E('schema_version_unsupported', `schema_version ${S(root, 'schema_version')} is not supported`, ln(root, 'schema_version'));
		const rt = S(root, 'runtime'); if (get(root, 'runtime') && !R.runtimes.includes(rt)) E('runtime_not_allowed', `runtime "${rt}" is not accepted`, ln(root, 'runtime'));
		const idRe = new RegExp(R.id_pattern);
		if (get(root, 'id') && !idRe.test(S(root, 'id') ?? '')) E('id_invalid', `id "${S(root, 'id')}" is not lowercase-kebab`, ln(root, 'id'));
		if (get(root, 'chip') && !idRe.test(S(root, 'chip') ?? '')) E('chip_invalid', `chip "${S(root, 'chip')}" is not lowercase-kebab`, ln(root, 'chip'));
		if (get(root, 'title') && !(S(root, 'title') ?? '').trim()) E('title_empty', 'title is empty', ln(root, 'title'));
		if (get(root, 'emits') && !R.emits.includes(S(root, 'emits'))) E('emits_not_allowed', `emits "${S(root, 'emits')}" is not one of the kinds Bolt knows`, ln(root, 'emits'));
		const pres = val(root, 'presentation'), wg = S(pres, 'widget'); if (wg !== undefined && !R.widgets.includes(wg)) E('widget_not_allowed', `presentation.widget "${wg}" is not accepted`, ln(pres, 'widget', ln(root, 'presentation')));
		const bridge = val(root, 'bridge'), http = val(root, 'http'), live = val(root, 'live');
		if (rt === 'bridge') {
			if (!bridge) E('block_missing', 'runtime: bridge needs a bridge: block', ln(root, 'runtime'));
			if (http || live) E('block_not_allowed', 'runtime: bridge must not have an http: or live: block', ln(root, http ? 'http' : 'live'));
		} else if (rt === 'http_local') {
			if (!http) E('block_missing', 'runtime: http_local needs an http: block', ln(root, 'runtime'));
			if (bridge || live) E('block_not_allowed', 'runtime: http_local must not have a bridge: or live: block', ln(root, bridge ? 'bridge' : 'live'));
			const hl = ln(root, 'http'), host = S(http, 'host'); if (host !== undefined && !R.http_hosts.includes(host)) E('http_host_not_loopback', `http.host "${host}" is not a loopback address`, ln(http, 'host', hl));
			const req = val(http, 'request'), m = S(req, 'method'); if (m !== undefined && !R.http_methods.includes(m.toUpperCase())) E('http_method_not_allowed', `http.request.method "${m}" is not accepted`, ln(req, 'method', hl));
			const pa = S(req, 'path'); if (pa !== undefined && !pa.startsWith('/')) E('http_path_invalid', 'http.request.path must start with /', ln(req, 'path', hl));
		} else if (rt === 'transform') {
			if (!get(root, 'transform')) E('block_missing', 'runtime: transform needs a transform: block', ln(root, 'runtime'));
			if (bridge || http || live) E('block_not_allowed', 'runtime: transform must not have a bridge:, http:, or live: block', ln(root, bridge ? 'bridge' : http ? 'http' : 'live'));
		} else if (rt === 'live') {
			if (!live) E('block_missing', 'runtime: live needs a live: block', ln(root, 'runtime'));
			if (bridge || http || get(root, 'detect')) E('block_not_allowed', 'runtime: live runs zero local code and must not have a bridge:, http:, or detect: block', ln(root, bridge ? 'bridge' : http ? 'http' : 'detect'));
			if (scripts.size > 0) E('live_scripts_not_allowed', 'runtime: live packs run zero local code and cannot bundle scripts/* files', ln(root, 'runtime'));
		}
		if (bridge) {
			const bl = ln(root, 'bridge'), cm = val(bridge, 'command'), cmds = ['macos', 'linux', 'windows'].filter((o) => S(cm, o) !== undefined);
			if (rt === 'bridge' && !cmds.length) E('command_missing', 'bridge.command defines none of macos, linux, windows', ln(bridge, 'command', bl));
			for (const o of cmds) {
				const cmd = S(cm, o), cl = ln(cm, o, ln(bridge, 'command', bl)), prob = commandProblem(o, cmd);
				if (prob) E(prob[0], prob[1], cl);
				for (const r of scriptRefs(cmd)) used.add(r);
				for (const t of cmd.split(/\s+/).filter(Boolean).slice(0, 2).filter((x) => !x.includes('{{'))) if (/\.(py|sh|js|mjs|rb|ps1)$/.test(t) && !/^([/~]|[A-Za-z]:\\)/.test(t)) E('script_path_relative', `${o} command names ${t} without {{scripts_dir}}; Bolt runs it in a fresh empty folder`, cl);
				const direct = /^\s*\{\{\s*scripts_dir\s*\}\}[/\\]([A-Za-z0-9._-]+(?:\/[A-Za-z0-9._-]+)*)/.exec(cmd);
				if (o !== 'windows' && direct && scripts.has(direct[1]) && !scripts.get(direct[1]).subarray(0, 2).equals(Buffer.from('#!'))) E('script_no_shebang', `${o} command runs scripts/${direct[1]} directly but the file has no #! line`, cl);
			}
			const pr = S(bridge, 'parse'); if (pr !== undefined && !R.parse.includes(pr)) E('parse_not_allowed', `bridge.parse "${pr}" is not accepted`, ln(bridge, 'parse', bl));
			const to = S(bridge, 'timeout_seconds'); if (to !== undefined && !(Number.isInteger(Number(to)) && Number(to) >= R.timeout_seconds[0] && Number(to) <= R.timeout_seconds[1])) E('timeout_out_of_range', `bridge.timeout_seconds ${to} is outside ${R.timeout_seconds.join(' to ')}`, ln(bridge, 'timeout_seconds', bl));
			const env = val(bridge, 'env'); if (env && env.t === 'm') for (const e of env.entries) {
				// the value must be exactly one ${env:NAME}, NAME the same as the key, and the variable named inside must itself be allowed (a secret-looking name is refused under any key)
				const m = e.value.t === 's' ? /^\$\{env:([A-Z][A-Z0-9_]{0,63})\}$/.exec(e.value.v) : null;
				if (!m || m[1] !== e.key) E('env_inline_value', `bridge.env.${e.key} value must be exactly \${env:${e.key}}`, e.line ?? ln(bridge, 'env', bl));
				if (m) { const nm = m[1]; if (BOLT_RULES.env.secret_name_parts.some((x) => nm.includes(x))) E('env_secret_name', `bridge.env.${e.key} passes on ${nm}, which Bolt treats as secret-bearing: it is forwarded only to apps shipped inside Bolt. Keep keys in the keychain or ~/.config/<id>/.env`, e.line ?? ln(bridge, 'env', bl)); else if (!BOLT_RULES.env.benign_passthrough.includes(nm)) E('env_not_allowed', `bridge.env.${e.key} passes on ${nm}, which is not on the launcher's list of variables an app may read`, e.line ?? ln(bridge, 'env', bl)); }
			}
		}
		const args = val(root, 'args'); for (const it of args?.items || []) {
			const fr = S(it, 'from'); if (fr !== undefined && !/^query\.word\(\s*\d+\s*\)$/.test(fr.trim())) E('args_from_unsupported', `args[].from "${fr}" is not supported`, ln(root, 'args'));
			const defNode = val(it, 'default');
			if (rt === 'bridge' && defNode !== undefined) {
				const defLine = ln(it, 'default', ln(root, 'args'));
				const scanDefault = (node) => {
					if (!node) return null;
					if (node.t === 's') {
						for (const n of R.forbidden_shell) if (node.v.includes(n)) return [node.v, n];
						return null;
					}
					if (node.t === 'l') {
						for (const x of node.items || []) { const hit = scanDefault(x); if (hit) return hit; }
						return null;
					}
					if (node.t === 'm') {
						for (const e of node.entries || []) { const hit = scanDefault(e.value); if (hit) return hit; }
						return null;
					}
					return null;
				};
				const hit = scanDefault(defNode);
				if (hit) E('args_default_shell_operator', `args[].default "${hit[0]}" contains the shell character ${hit[1]}`, defLine);
			}
		}
		// checks verify already makes with its own codes (top-level keys, timeout range, inline env, loopback host, method) are not reported twice
		const DUP = new Set(['env_inline_value', 'timeout_out_of_range', 'http_host_not_loopback', 'http_method_not_allowed', 'action_kind', 'http_parse']);
		for (const pr of a.problems.filter((x) => x.code !== 'runtime_not_allowed' && !DUP.has(x.code) && !(/^(unknown_field|missing_field)$/.test(x.code) && /^the app file/.test(x.message)) && !(x.code === 'missing_field' && /"(bridge|http|live)" is required/.test(x.message)))) add(pr.level || 'error', pr.code, pr.message, file, pr.line || ln(root, 'actions') || 1);   // a problem that knows its line (transform, recognize) points there
	}
	for (const r of used) if (!scripts.has(r)) add('error', 'script_missing', `an app runs {{scripts_dir}}/${r} but the pack has no scripts/${r}`, `scripts/${r}`);
	const usedAll = dataFilesUsed(used, [...scripts.keys()], (n) => scripts.get(n));
	// The launcher: a named script over 2 MB is "too large to check" and the app is not run
	for (const [n, c] of scripts) if (c.length > MAX_HASHED_FILE_BYTES) { const named = used.has(n); add(named ? 'error' : 'warning', 'script_too_large', `scripts/${n} is ${(c.length / 1048576).toFixed(1)} MB; Bolt hashes a script only up to 2 MB and will not run an app that names a larger one${named ? '' : ' (this one is not named, so it is only dead weight)'}`, `scripts/${n}`); }
	// The launcher hashes only the manifest and scripts named as {{scripts_dir}}/<file>. A helper that a script reads (config.json) but no command names is outside the approval hash.
	for (const n of usedAll) if (scripts.has(n) && !used.has(n)) add('warning', 'helper_not_hashed', `scripts/${n} is read by a script but no command names it as {{scripts_dir}}/${n}, so Bolt's approval hash does not cover it: it can change after the person approved the app without asking again`, `scripts/${n}`);
	for (const n of scripts.keys()) if (!usedAll.has(n)) add('warning', 'script_unused', `scripts/${n} is not run by any app file`, `scripts/${n}`);
	// what the install prompt's text search will list for the person installing: the manifests and the scripts they run
	// Bolt reads every file the app file names as {{scripts_dir}}/<file> (a .json helper as well as a script) and the app file itself; a file only imported or read by a script is not scanned
	const scanned = [...used].filter((n) => scripts.has(n)).map((n) => ({ name: n, text: scripts.get(n).toString('utf8') }));
	// Declared hosts are unioned across every app in the pack; Bolt scans per app, so a multi-app pack may show fewer of these warnings than Bolt (never more).
	const declaredHosts = []; for (const a of apps) declaredHosts.push(...declaredHostsOf(a.tree));
	for (const f of files.filter((x) => x.kind === 'user_utility')) scanned.push({ name: path.basename(f.path), text: f.content.toString('utf8'), app: true });
	for (const m of scanMentions(scanned, declaredHosts)) add('warning', 'script_mentions', `the install prompt will list: ${m}. A courtesy search, not a verdict: change the text if it is not what the app does${/keychain/.test(m) && /bolt_app_kit\.py/.test(m) ? '. The vendored kit contains the keychain reader; it runs only if your script calls kit.get_secret. The prompt lists it either way, and that is true of what the file can do' : ''}`, 'scripts');
	return { findings: dedupe(findings), apps, unknownAssess };
}
const dedupe = (fs_) => { const seen = new Set(); return fs_.filter((f) => { const k = `${f.code}|${f.file}|${f.message}`; if (seen.has(k)) return false; seen.add(k); return true; }); };

// What Bolt shows in its confirm, recomputed from the files.
export function confirmPreview({ apps, files, scriptsList, signer, unknownAssess = false }) {
	const tier = Math.max(1, ...apps.map((a) => a.tier), scriptsList.length ? 3 : 1);
	const perms = new Set(apps.flatMap((a) => a.permissions)); if (scriptsList.length) perms.add('runs_commands');
	const reasons = [...apps.flatMap((a) => a.reasons), ...scriptsList.map((s) => `the pack includes a script (${s})`)];
	return {
		tier: unknownAssess ? 'unknown' : tier, risk: unknownAssess ? 'unknown' : tier >= 3 ? 'high' : tier === 2 ? 'medium' : 'low', estimate: true,
		permissions: [...perms].sort().map((id) => ({ id, text: plainPermission(id) })), reasons,
		apps: apps.map((a) => ({ id: a.id, tier: a.tier })), files: files.map((f) => ({ path: f.path, kind: f.kind, sha256: sha(f.content) })),
		signer, note: 'This is an estimate. Bolt reads the files itself at install and may rate them higher. Bolt asks the installer to confirm. A device whose company policy allows only approved apps refuses a pack signed only by its author.',
	};
}

const KNOWN_LISTING_PERMISSIONS = new Set([
	'reads_clipboard', 'reads_launcher_input', 'copies_to_clipboard', 'opens_links', 'opens_launcher_app',
	'runs_commands', 'network', 'files', 'app_storage', 'vault_grant', 'accepts_files', 'accepts_paste',
	'uses_ocr', 'uses_extract_text', 'uses_local_ai', 'uses_e2ee', 'runs_own_command_on_press', 'agent_tools',
]);
const LEGACY_LISTING_PERMISSIONS = new Set(['reads_clipboard', 'reads_launcher_input', 'copies_to_clipboard', 'opens_links', 'runs_commands', 'network', 'files', 'agent_tools']);
const LISTING_ID_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const LISTING_CHIP_RE = /^[A-Za-z0-9][A-Za-z0-9_+-]{0,63}$/;
const HOST_LABEL_RE = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const listingTierFloor = (entries) => (entries || []).reduce((max, e) => Math.max(max, e?.kind === 'snippet' || e?.kind === 'search_engine' ? 1 : e?.kind === 'user_utility' ? 2 : 3), 1);

function opensLinksArgOk(arg) {
	if (arg === '*') return true;
	const colon = arg.indexOf(':');
	const host = colon < 0 ? arg : arg.slice(0, colon);
	const port = colon < 0 ? null : arg.slice(colon + 1);
	if (!host || host.length > 253 || !host.split('.').every((l) => HOST_LABEL_RE.test(l))) return false;
	if (port === null) return true;
	if (!/^[1-9]\d{0,4}$/.test(port)) return false;
	const n = Number(port);
	return Number.isInteger(n) && n >= 1 && n <= 65535;
}

function checkListingPermission(p, allowedSet) {
	if (typeof p !== 'string') return `invalid permission entry ${JSON.stringify(p)}`;
	const raw = p;
	const colon = raw.indexOf(':');
	if (colon < 0) return allowedSet.has(raw) ? null : `unknown permission "${raw}"`;
	const base = raw.slice(0, colon), arg = raw.slice(colon + 1);
	if (!allowedSet.has(base)) return `unknown permission "${raw}"`;
	if (base === 'opens_links') return opensLinksArgOk(arg) ? null : `invalid opens_links permission scope "${raw}"`;
	if (base === 'opens_launcher_app') return LISTING_CHIP_RE.test(arg) ? null : `invalid opens_launcher_app chip "${raw}"`;
	return `permission "${base}" does not accept a scope suffix ("${raw}")`;
}

// Mirror of Boltex's signed-listing verifier rules.
// Empty array means current Boltex accepts bundle.json.listing.
export function listingProblems(listing, entries = []) {
	if (!listing || typeof listing !== 'object' || Array.isArray(listing)) return ['listing must be a JSON object'];
	const errs = [];
	if (listing.schema_version !== 1) errs.push(`listing schema_version must be 1 (got ${listing.schema_version})`);
	if (typeof listing.id !== 'string' || !LISTING_ID_RE.test(listing.id)) errs.push('listing id must be lowercase letters, digits and dashes');
	for (const k of ['title', 'role', 'saves']) if (typeof listing[k] !== 'string' || !listing[k].trim()) errs.push(`listing ${k} is required`);
	if (!listing.author || typeof listing.author !== 'object' || typeof listing.author.name !== 'string' || !listing.author.name.trim()) errs.push('listing author.name is required');
	if (listing.author?.link != null && (typeof listing.author.link !== 'string' || !/^https:\/\/\S+$/.test(listing.author.link) || /[\u0000-\u001f\u007f]/.test(listing.author.link))) errs.push('listing author.link must start with https://');
	const floor = listingTierFloor(entries);
	if (!Number.isInteger(listing.tier) || listing.tier < 1 || listing.tier > 3) errs.push('listing tier must be 1, 2 or 3');
	else if (listing.tier < floor) errs.push(`listing says tier ${listing.tier} but the pack's entries are at least tier ${floor}`);
	if (listing.permissions !== undefined && !Array.isArray(listing.permissions)) errs.push('listing permissions must be an array');
	else for (const p of listing.permissions || []) {
		const err = checkListingPermission(p, KNOWN_LISTING_PERMISSIONS);
		if (err) errs.push(err);
	}
	const hasScript = (entries || []).some((e) => e?.kind === 'script');
	if (!hasScript && (!Array.isArray(listing.tests) || listing.tests.length === 0)) errs.push('listing must carry at least one checker test');
	return errs;
}

// Stricter check matching older Boltex (<=1.0.11) listing verifiers (8 perms + non-empty tests for all tiers).
// Used by cmdPack to decide whether omitting bundle.json.listing preserves backward compatibility.
export function legacyListingProblems(listing, entries = []) {
	const errs = [...listingProblems(listing, entries)];
	if (!listing || typeof listing !== 'object' || Array.isArray(listing)) return errs;
	for (const p of Array.isArray(listing.permissions) ? listing.permissions : []) {
		if (typeof p !== 'string') { errs.push(`legacy invalid permission entry ${JSON.stringify(p)}`); continue; }
		const base = p.split(':')[0];
		if (!LEGACY_LISTING_PERMISSIONS.has(base)) errs.push(`legacy unknown permission "${p}"`);
	}
	if (!Array.isArray(listing.tests) || listing.tests.length === 0) errs.push('listing must carry at least one checker test');
	return errs;
}

// Derive the expected bundle entry kind from its path relative to manifests/.
export function kindForManifestPath(rel) {
	if (rel.startsWith('utilities/')) return 'user_utility';
	if (rel.startsWith('scripts/')) return 'script';
	if (rel.startsWith('snippets/')) return 'snippet';
	if (rel.startsWith('search_engines/')) return 'search_engine';
	return null;
}

// Compare a pack's signed bundle.json listing against the tier and permissions recomputed from the files.
export function listingMismatchProblems(listing, confirm) {
	if (!listing || typeof listing !== 'object' || Array.isArray(listing) || !confirm) return [];
	const errs = [];
	if (confirm.tier === 'unknown') {
		if (typeof listing.tier === 'number') errs.push(`listing says tier ${listing.tier} but the app files could not be assessed`);
	} else if (Number.isInteger(listing.tier) && typeof confirm.tier === 'number' && listing.tier < confirm.tier) {
		errs.push(`listing says tier ${listing.tier} but the app files need tier ${confirm.tier}`);
	}
	const required = listingPermissions((confirm.permissions || []).map((p) => p.id));
	const declared = new Set(Array.isArray(listing.permissions) ? listing.permissions.filter((x) => typeof x === 'string') : []);
	for (const p of required) {
		const covered = declared.has(p) || (p.startsWith('opens_links:') && (declared.has('opens_links') || declared.has('opens_links:*')));
		if (!covered) errs.push(`listing omits required permission "${p}" computed from the app files`);
	}
	return errs;
}

// Checks on a pack's own listing, mirroring the launcher and the verifier.
export function checkPackShape(meta, man, count) {
	const out = [], add = (...a) => out.push(mk(...a)), P_ = P;
	if (meta.schema_version !== P_.bundle_schema_version) add('error', 'bundle_schema_version', `bundle.json schema_version is ${meta.schema_version}`, 'bundle.json');
	if (meta.listing !== undefined) {
		for (const msg of listingProblems(meta.listing, meta.entries || [])) add('error', 'listing_invalid', msg, 'bundle.json');
	}
	if (count > P_.max_entries) add('error', 'too_many_files', `the pack holds ${count} entries`, 'bundle.json');
	if ([...man.values()].reduce((n, c) => n + c.length, 0) > P_.max_unpacked_bytes) add('error', 'pack_too_large', 'the pack unpacks to more than 64 MB', 'bundle.json');
	const listed = new Set();
	for (const e of meta.entries || []) {
		const p = String(e.path);
		if (listed.has(p)) add('error', 'entry_duplicate_path', `bundle.json lists ${p} more than once`, p);
		listed.add(p);
		const rel = p.startsWith('manifests/') ? p.slice(10) : null;
		if (rel === null) { add('error', 'entry_outside_manifests', `${p} is not under manifests/`, p); continue; }
		if (rel.length > P_.max_entry_path_chars || !rel.split('/').every((s) => plainName(s))) add('error', 'entry_path_not_plain', `${p} has a name Bolt refuses`, p);
		const expected = kindForManifestPath(rel);
		if (expected !== null && e.kind !== expected) {
			add('error', 'entry_kind_mismatch', `${p} declares kind "${e.kind}" but its path requires "${expected}"`, p);
			continue;
		}
		if (expected === null && ['user_utility', 'script', 'snippet', 'search_engine'].includes(e.kind)) {
			add('error', 'entry_kind_mismatch', `${p} declares kind "${e.kind}" outside its folder under manifests/`, p);
			continue;
		}
		if (P_.installed_kinds.includes(e.kind)) continue;
		add('warning', P_.skipped_kinds.includes(e.kind) ? 'entry_kind_skipped' : 'entry_kind_unknown', `${p} is a ${e.kind}; the launcher drop does not install it`, p);
	}
	// The launcher keeps every app file in one folder and macOS and Windows compare names without letter case, so utilities/cve.yaml and utilities/CVE.yaml would be one file there (the same rule layoutProblems applies to scripts/). Bolt refuses such a pack (its installer compares each path component without letter case when it registers an entry); verify used to say valid.
	const utilLower = new Map();
	for (const k of man.keys()) if (k.startsWith('utilities/')) { const l = k.toLowerCase(); if (utilLower.has(l)) add('error', 'utilities_case_clash', `${utilLower.get(l)} and ${k} differ only in letter case; one would replace the other on macOS and Windows`, k); else utilLower.set(l, k); }
	if (meta.manifest_count !== man.size) add('error', 'manifest_count_mismatch', meta.manifest_count === undefined ? `bundle.json is missing manifest_count, and the pack holds ${man.size} manifest file${man.size === 1 ? '' : 's'}` : `bundle.json says manifest_count ${meta.manifest_count}, but the pack holds ${man.size} manifest file${man.size === 1 ? '' : 's'}`, 'bundle.json');
	for (const k of man.keys()) if (!listed.has(`manifests/${k}`)) add('error', 'file_not_listed', `manifests/${k} is in the pack but bundle.json does not list it`, `manifests/${k}`);
	return out;
}
