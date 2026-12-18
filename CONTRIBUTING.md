# Contributing a Boltex App

> **Community app submissions are open now.** Pull requests that add a community app to
> `apps/` (tier 1, tier 2, and reviewed zero-script declarative `runtime: live` apps with
> `--allow-live`), alongside fixes to the toolkit, the kit, the examples and the docs, are
> welcome under Apache-2.0 with a Developer Certificate of Origin sign-off (`git commit -s`).

AI coding agents: read [AGENTS.md](AGENTS.md) instead; it is the same process in a stricter
form.

> **6-Month Boltex Builders Challenge ($100/month per category):** From December 2026 through May 2027, we award $100/month each for Best Boltex App, Best Workflow Demo/Video, and Best Team/Role Agent Playbook. Effective immediately (December 2026 onward), the $100/month Best Boltex App prize requires a substantial `runtime: live` (HTTP/SSE/WS/ACP), `runtime: http_local`, or `runtime: bridge` (script, REST API portal, or stdio MCP bridge) app; standalone snippets, search engines, basic regex transforms, and simple recognizers remain welcome as unpaid gallery PRs when genuinely useful, but are not eligible for the cash prize. Submit zero-script `runtime: live` apps via PR here (`--allow-live`) plus Discussions; keep `bridge`, MCP, and `http_local` apps in your own public GitHub repo (`--personal`, passing `lint --personal`, `check`, and `verify`) and post in GitHub Discussions (`Show and tell`) with a real Boltex GUI recording. See full rules at [sparcle.app/challenge](https://sparcle.app/challenge/).

## What are you contributing?

| Contribution | Status | What to run and include |
|---|---|---|
| Toolkit, kit, examples, `demo-servers/`, or docs | **Welcome now** | Run `node --test toolkit/test/*.test.mjs` and `(cd kit/python && python3 -m unittest discover -s tests)`. If `kit/python/bolt_app_kit/` changed, re-vendor examples with `./bolt-apps kit vendor --flat <app>`. Sign off every commit (`git commit -s`). |
| New apps in `apps/` | **Open now** | Run `bolt-apps lint apps/<id> --json` and `bolt-apps verify apps/<id>` (add `--allow-live` for declarative `runtime: live` apps). Standalone snippets, search engines, transforms, and recognizers remain welcome for the unpaid gallery when genuinely useful; $100/mo Challenge App entries require `runtime: live` (via PR here + Discussions) or `bridge`/`http_local`/MCP (in your own public repo with `--personal`, `check`, `verify`, plus Discussions) with a 15-to-60-second real Boltex GUI clip. Sign off every commit (`git commit -s`). |

## 1. Build it in Boltex

Make the app the way you would for yourself, and use it for a few days.

- **Snippet:** Settings, Search & Commands, Snippets.
- **Search engine:** Settings, Search & Commands, Search Engines.
- **User App:** a `runtime: transform` or zero-script declarative `runtime: live` YAML file in your User Apps folder (Settings,
  Desktop App, User Apps, Open folder).

Reference: [Extend Boltex](https://sparcle.app/docs/extend/).

## 2. Write the app folder

Either use **Share to gallery** in Boltex when it ships, which writes the folder for you, or
make it by hand:

```
apps/<id>/
  bolt-app.json              what it is, who it is for, what it saves, tier, permissions, tests
  README.md                  a short page: what it does, an example, its permissions
  snippets/<key>.json        if it has a snippet
  search_engines/<id>.json   if it has a search engine
  utilities/<id>.yaml        if it has a User App
```

`<id>` is lowercase letters, digits and dashes, and matches the folder name. The shape of
`bolt-app.json` is in [`schema/bolt-app.schema.json`](schema/bolt-app.schema.json) and
explained in [CHECKER.md](CHECKER.md).

Use made-up data everywhere: `@example.com` addresses, `ACME-123` style IDs, no real names,
no keys or tokens, no internal links.

## 3. Run the checks

```
bolt-apps lint apps/<id> --json
bolt-apps verify apps/<id>
```

For zero-script declarative `runtime: live` apps with a non-loopback `https://` or `wss://`
endpoint and `live.allowed_hosts`, pass `--allow-live` to `lint` and `pack`. Without
`--personal`, `lint` also scans `bolt-app.json`, `README.md`, `snippets/`, `search_engines/`
and `utilities/` for secrets (`sensitive_secret`), non-example email addresses (`sensitive_email`),
and internal or local URLs (`sensitive_internal_url`).

Fix every error and paste both outputs into your pull request. [CHECKER.md](CHECKER.md)
lists every finding code.

`bolt-apps check apps/<id>` will replace `verify` once it is published for snippets, search
engines and transforms (today it exits 2 and says so). It loads your app with Boltex's own
code in a clean setup, runs your tests, works out the tier and the permissions, and looks
for secrets and personal data. When it runs for your app, paste its output instead.

## 4. Open a pull request

One app per pull request. Use the template; it asks for the kind, tier, permissions, what
the app saves, the output from section 3, and confirmation that you used demo data only. Sign off
every commit (`git commit -s`), see [Licence](#licence) below.

Line endings: the repo stores text files with LF, and `.gitattributes` keeps `*.cmd` and `*.bat` as CRLF.
If you cloned before `.gitattributes` was added (common on Windows), run `git add --renormalize .` once,
or clone again, so your files do not show as modified.

## Review

1. The checker and repo-wide `leak-scan` run in CI. A red check blocks the merge.
2. Passing `lint` and `verify` is a baseline safety floor, not an automatic merge guarantee. A maintainer at Sparcle reviews every submission for real-world usefulness, reliability, and gallery fit (usually within a week).
3. When it is merged it appears in the gallery. An app a Sparcle reviewer checked gets the
   `reviewed` label, shown as **Reviewed by Sparcle**: Sparcle checked this version's
   declared permissions and behaviour. It is not a guarantee.

Votes (thumbs-up reactions) and comments are welcome on any pull request. They are
recognition; they do not decide whether an app is accepted.

## What gets rejected

- Anything the checker refuses (see [CHECKER.md](CHECKER.md)), or anything that fails `node --test toolkit/test/leak-scan.test.mjs`.
- Submissions without real Boltex desktop testing: terminal, Node, or Python "CLI replay" GIFs where Boltex was never run are declined, as are mock servers returning canned JSON, `fixture_default: true` sample-only Challenge demos, or `--personal` Challenge repos with obfuscated code, binaries, remote-eval (`curl` piped to `sh`), or missing setup instructions.
- Gaming the Builders Challenge: maximum 2 entries per person per category per month; multi-accounting, sockpuppet comments, or coordinated upvote rings permanently disqualify all associated entries.
- Thin 1-endpoint wrappers without meaningful Boltex UX (such as `vault_item_hint`, `pii_floor: masked`, multi-view navigation, charts/tables/streaming, or practical workflow actions) or low-utility AI-generated slop (brittle regex lookup-table toys such as hardcoded single-timezone conversions or single-digit arithmetic, contrived rigid formats, or zero-effort boilerplate).
- Redundant clones of Boltex's built-in capabilities (such as generic regex PII/secret redactors that duplicate Boltex's built-in local masking) unless they add genuinely missing regional formats or a distinct workflow.
- Narrow single-locale or one-off personal templates (for example, a basic static local shop snippet): universally usable tools and high-impact regional compliance/PII packs (for example, missing national ID, tax, or banking PII detectors) are welcome in the gallery, whereas single-locale templates belong in personal packs (`bolt-apps pack <folder> --personal`) rather than the shared gallery.
- Tier 3 content (commands, files, network, AI agent tools) without a Sparcle review. By default the gallery takes tier 1 and 2 only; passing `--allow-live` opts in zero-script declarative `runtime: live` apps (a non-loopback `https://` or `wss://` endpoint, `live.allowed_hosts`, and bounded actions) after review. Script (`bridge`), `http_local`, and loopback apps are not accepted in the gallery; build them for yourself with `bolt-apps pack <folder> --personal` and install by dropping the file on the Boltex launcher or Boltex Apps (not Admin settings); see [toolkit/README.md](toolkit/README.md).
- Real personal data, customer data, secrets, keys, tokens or internal links.
- An app that copies another one without adding anything, or drops the original author's
  credit (keep `derived_from`).
- An app that impersonates a company, a product or a person, or misleads about what it does.
- Anything against the [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence

This repository is licensed under the [Apache License 2.0](LICENSE). By contributing you
agree your contribution is licensed under it too.

Every commit must carry a Developer Certificate of Origin sign-off
([developercertificate.org](https://developercertificate.org/)), a line at the end of the
commit message that says you have the right to submit the work:

```
Signed-off-by: Your Name <you@example.com>
```

`git commit -s` adds it for you. Use the name and email you want credited.

A DCO check runs on every pull request ([`.github/workflows/dco.yml`](.github/workflows/dco.yml))
and fails if any commit lacks a sign-off. To fix it, sign off the missing commits and push
again:

```
git rebase --signoff origin/main
git push --force-with-lease
```

### File headers

No licence header is required in any file. The [LICENSE](LICENSE) and [NOTICE](NOTICE) files
cover the whole repository. You may add `SPDX-License-Identifier: Apache-2.0` as a comment at
the top of a file you write, but do not add it to existing files, and never edit the kit
sources (`kit/python/bolt_app_kit/`) or any vendored copy (`*__bolt_app_kit.py`): Boltex pins
them by content, so a changed byte breaks them. Do not copy code or text from other projects
or from the third-party services listed in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) unless its licence allows it, and say where
it came from in your pull request.

## Credit and spotlights

Your name and link from `bolt-app.json` are shown on the app's card and on Boltex's install
screen. We feature authors in a monthly spotlight only if you tick the spotlight box in
the pull request template; you can withdraw at any time by commenting on your pull
request. Standard gallery contributions are voluntary with no guaranteed payment; eligible merged apps may enter the monthly Boltex Builders Challenge (December 2026 through May 2027) under the rules at [sparcle.app/challenge](https://sparcle.app/challenge/).
