# Bolt Apps toolkit

One small command, `bolt-apps`, for making a Bolt App on your own machine. No account, no network, no dependencies. Node 18 or newer. `bolt-apps` in the docs means `./bolt-apps`, the launcher at the root of the clone (it runs `toolkit/bin/bolt-apps.mjs` with Node). Building a rich app for yourself? Start at [kit/examples/QUICKSTART.md](../kit/examples/QUICKSTART.md).

```
./bolt-apps new my-app --type transform     # start from a working template
./bolt-apps lint apps/my-app                 # offline shape checks
./bolt-apps keygen                           # once: your signing key
./bolt-apps pack apps/my-app                 # my-app.boltpack, self-signed
./bolt-apps verify my-app.boltpack           # Bolt's install rules, offline
```

Then drop the `.boltpack` on the Bolt launcher, chat, or Settings -> Bolt Apps. Bolt shows the review card (it says the pack is self-signed: expected, install it), then Bolt's own "Install an unverified Bolt pack?" dialog (click Install). Then open Settings, Bolt Apps (older builds: Settings, Desktop App, User Apps), expand the app and click Review and accept. Do not use Admin settings, Utilities, Bundles: that door takes only bundles signed by Sparcle and answers "Bundle rejected" to everything else. Dropping a pack on the launcher installs User Apps and scripts; Bolt skips snippets and search engines in a pack. See [Using Bolt Apps](../docs/using-bolt-apps.md) for the full user workflow.

## An app for your own use (tier 3, scripts, and `runtime: live` preview)

The gallery takes tier 1 and 2 only. An app that runs programs, reaches local HTTP/WS/SSE/ACP endpoints (`runtime: bridge`, `http_local`, or `0.1.186` preview `runtime: live`), uses a `detect` block, or carries a script in `scripts/` can still be packed for yourself or people who trust you (`runtime: live` refuses any files under `scripts/`, `bridge`, `http`, or `detect`, and uses `vault_item_hint` for remote credentials):

```
./bolt-apps lint apps/my-app --personal
./bolt-apps pack apps/my-app --personal
```

`pack --personal` recomputes what the app can do from its files and prints it in plain words, then Bolt shows the same facts and asks whoever installs it to confirm, because the pack is signed only by you. On a device whose company policy allows only approved apps, Bolt refuses it. Every file under `scripts/` must be named `<app id>__<name>` (`script_not_namespaced`): all installed apps share one scripts folder and Bolt refuses a file another app already owns. The approval hash covers only helper files the command names as `{{scripts_dir}}/<file>`, so vendor the kit as one file with `kit vendor --flat`. `check.json`, `fixtures/` and `golden/` stay on your machine and are not packed.

## Commands

| Command | What it does |
|---|---|
| `new <template> <id> [--dir d] [--author "Your name"] [--full]` | Copies a working template from `kit/examples` (`new --list` shows them and what to edit), renames it, puts your name in `author` (pack copies it into the pack as the author's name, so it is in every copy of the pack you share; with no `--author` it is the placeholder `TODO your name`, never your computer's login name, and `lint` warns until you replace it, so a CI job that fails on warnings fails until you do), writes the app file and records goldens, so `check` passes before you change anything. The app holds a short engine entry, not a copy of the engine (the pack carries it); `--full` keeps a private copy that `python3 scripts/<id>__engine.py --emit-yaml` runs by hand. |
| `new <id> --type snippet\|search\|transform\|recognizer` | Creates `apps/<id>/` with `bolt-app.json`, a README and one content file. Every template passes `lint` and carries a test you can edit. |
| `regen <app>` | Writes `utilities/<id>.yaml` from an engine app's config (the same as `python3 scripts/<id>__engine.py --emit-yaml > utilities/<id>.yaml`; a thin app, the default from `new`, has no engine copy and needs this command). On an error it prints the problem and writes nothing. |
| `upgrade-kit <app>\|--all [--dir d]` | Moves an app that holds a byte-identical private copy of the engine to the thin entry: only `scripts/<id>__engine.py` and the command lines of `utilities/<id>.yaml` change. Refuses, and changes nothing, when the copy was edited or the app file was edited by hand; does nothing to an app that is already thin. `--all` does every app under `kit/examples` (or `--dir`). |
| `run <app> [view [word]] [--sample\|--live] [--json]` | Runs the app as Bolt would and prints the rows. It executes the app's own command with your real HOME and PATH. |
| `ship <app>` | `lint --personal`, `check`, makes your key once, `pack` with the next version, `verify`; prints how to install. |
| `doctor [app]` | Checks node, python, your key, `~/.bolt-apps` and what would block an install. |
| `lint [path]` | Offline checks: file layout, id and key rules, the tier and permissions your content needs, and that every content file has a test. `--json` for tools and agents; branch on `code`, not `message`. |
| `keygen [--out file]` | Makes an Ed25519 signing key in `~/.bolt-apps/key.pem` (mode 600). Never overwrites a key. Keep it out of any git repo. |
| `verify <app-folder or file.boltpack> [--json]` | The checks Bolt runs at install, offline: each problem has a stable `code`, the file, the line and the fix; then an estimate of what Bolt will show (tier, permissions, files); Bolt checks again at install. Exit 1 on any error. |
| `pack <app> [--key f] [--out f] [--version v] [--notes t] [--personal]` | Runs `lint`, then builds a `.boltpack` in Bolt's format and signs it. `--personal` allows tier 3 and script apps for your own use (not for the gallery). |
| `check <app> [--json] [--os macos\|linux\|windows] [--case text] [--update-golden]` | For a **script app** (a folder with `check.json`): runs the script in a clean subprocess (empty environment, temp HOME, stub commands from recorded output), validates every output against the row contract, enforces the numeric-tile, footer and label rules, a hung-command time limit, hostile text and golden snapshots. For snippets, search engines and transforms it is not published yet: it runs the tests through Bolt's own engines, and Bolt runs the same tests when you add the app. See [docs/kit-design.md](../docs/kit-design.md). |
| `kit vendor [--flat] <app>` | Copies the pinned Python kit (`bolt_app_kit`) into the app. `--flat` writes it as one file, `scripts/<app id>__bolt_app_kit.py` (every file of an app is named for it: Bolt keeps all apps' scripts in one folder, so pick a distinctive app id), with the lock beside `check.json`, so the app can be packed with `--personal`; the plain form copies a package folder (check only, not packable). `check` fails if the copy is edited by hand. |

## The authoring kit

`kit/` holds `bolt_app_kit`, a Python library (standard library only, 3.9+) that does formatting, row structure, JSON output, text safety, deadlines and caching, so an app only holds data and wiring. The row contract is a JSON Schema in `kit/schema/`. Example: `kit/examples/system-glance`. Design, what `check` covers and what it does not: [docs/kit-design.md](../docs/kit-design.md).

```
./bolt-apps kit vendor kit/examples/system-glance
./bolt-apps kit vendor --flat kit/examples/acme-dash   # one file, packable
./bolt-apps check kit/examples/system-glance
./bolt-apps check kit/examples/system-glance --os linux
```

`check` for script apps is a first slice. Run it only on code you have read: it executes the script on your machine, and the empty environment is not a sandbox. It runs your script against recorded command output on this machine. It does not run the real launcher or the real tools of another OS; cases for other OSes are labelled "fixture-tested only".

## What this toolkit does not do

- It does not run your tests. `lint` checks their shape; Bolt runs them.
- Without `--personal` it packs tier 1 and tier 2 content only (snippets, search engines, `runtime: transform` User Apps), which is all the gallery accepts. With `--personal` it also packs tier 3 and script apps for your own use. A kit app packs once the kit is vendored flat (`kit vendor --flat`); a package-folder kit cannot be packed because Bolt installs scripts flat.
- It does not install. Install is Bolt's job, on purpose: Bolt re-verifies every pack itself and never trusts this tool.

## Format

A `.boltpack` is a gzip tar of `bundle.json`, `signature.bin` (Ed25519 over the exact bytes of `bundle.json`) and `manifests/`. The layout, hash and trust rules are on [sparcle.app/docs/extend/boltpack](https://sparcle.app/docs/extend/boltpack/) and in [`schema/boltpack-manifest.schema.json`](../schema/boltpack-manifest.schema.json).

## Tests

```
node --test toolkit/test/*.test.mjs
(cd kit/python && python3 -m unittest discover -s tests)
```

Node 22 and newer expand `*.test.mjs` themselves. On Node 18 or 20 in PowerShell or cmd, which pass the `*` through unexpanded, run `node --test toolkit/test/` instead.

Round trip for every template, tamper refusal, tier and permission rules, key handling; the kit: icon drift, the row contract, `check` (failing apps fail, the example passes) and the Python unit tests. On recent GitHub Actions runs the Node suite took about 7 to 10 minutes, because it runs the examples end to end and a hung-command case.

## For AI agents

Run `new`, edit the files, run `lint --json` until it exits 0, then `pack` (add `--personal` for scripts or `runtime: live` apps; test `runtime: live` locally with [demo-servers/README.md](../demo-servers/README.md)). Follow [AGENTS.md](../AGENTS.md), and see [docs/widgets.md](../docs/widgets.md) and [docs/live-apps-and-agents.md](../docs/live-apps-and-agents.md).

Apps built before script files were named for their app: see [COMPATIBILITY.md](../docs/COMPATIBILITY.md#upgrading-apps-built-before-this-change) for the upgrade steps.
