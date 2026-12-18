<!--
Both Path 1 (toolkit, kit, examples, demo servers, or docs) and Path 2 (community app
submissions to apps/ for tier 1, tier 2, and reviewed declarative runtime: live apps) are
open now. Delete the unused Path section and sign off every commit: git commit -s
-->

## Path 1: Toolkit, kit, examples, demo servers, or docs

<!-- Use this section for toolkit/, kit/, demo-servers/, docs/, schema/, or root doc PRs. Delete Path 2 if not submitting an app. -->

### Summary

<!-- What changed and why? -->

### Checks and sign-off

```
<!-- Paste results from:
node --test toolkit/test/*.test.mjs
(cd kit/python && python3 -m unittest discover -s tests)
-->
```

- [ ] Every commit carries a DCO sign-off (`git commit -s`).
- [ ] If `kit/python/bolt_app_kit/` changed, I re-vendored `kit/examples/*` with `./bolt-apps kit vendor --flat <app>`.
- [ ] `node --test toolkit/test/*.test.mjs` passes (no em/en dashes, docs drift, leak scan, or legal failures).
- [ ] `(cd kit/python && python3 -m unittest discover -s tests)` passes.

---

## Path 2: Community app submission (`apps/`)

<!-- Community submissions to apps/ accept tier 1, tier 2, and reviewed zero-script declarative runtime: live (--allow-live) apps. -->

### App

- **Id:** `apps/<id>`
- **Kind:** <!-- snippet / search engine / User App (transform) / declarative runtime: live (--allow-live); list each one -->
- **Tier:** <!-- 1 data only, 2 acts inside Bolt, or declarative runtime: live (allow-live). Script/bridge tier 3 apps are not accepted. -->
- **Permissions:** <!-- exactly as in bolt-app.json, e.g. reads_clipboard, copies_to_clipboard -->

### What it does and what it saves

<!-- One or two sentences. Who is it for? What does it save today? Note: passing lint/verify is a safety floor, not a merge guarantee; duplicate regex PII redactors, hardcoded lookup-table toys, and contrived single-use formats are declined. -->

### Real Boltex demo (required for gallery review & Challenge)

<!-- Attach a 15-to-60-second screen recording or GIF captured inside the actual Boltex desktop app showing dynamic input and live state.
     Terminal, Node, or Python CLI-replay GIFs, mock servers, and fixture_default fake demos are not accepted.
     Note for Builders Challenge (Dec 2026 onward): $100/mo App entries require runtime: live (PR here with --allow-live + Discussions) or bridge/http_local/MCP apps (in your own public repo with --personal, check, and verify, posted in Show and tell Discussions). Standalone snippets, search engines, transforms, and recognizers are welcome for the unpaid gallery only. -->

### Checker output

<!-- Paste the full output of: bolt-apps check apps/<id>
     Until check is published for snippets, search engines and transforms (it exits 2 and says so),
     paste the output of: bolt-apps lint apps/<id> --json , bolt-apps verify apps/<id> , and
     node --test toolkit/test/leak-scan.test.mjs -->

```
```

### Confirm

- [ ] I installed and tested this app inside the Boltex desktop app with dynamic input/state (not a CLI-replay script, toy mock server, or `fixture_default` stub) and attached a real Boltex screen recording or GIF above.
- [ ] This app is broadly useful (or a high-impact regional compliance/PII pack, not a narrow single-locale template) and does not duplicate Boltex's built-in features (such as generic local PII masking) or an existing gallery app.
- [ ] Every sample and test uses made-up data only (`@example.com`, `ACME-123`). No real names, emails, keys, tokens or internal links.
- [ ] `bolt-apps check` passes with no errors (until it is published for this kind of app: `lint`, `verify`, and `node --test toolkit/test/leak-scan.test.mjs` pass with no errors).
- [ ] Every content file has a test that fails when the app is wrong.
- [ ] If this app is based on another, `derived_from` names it and its author keeps credit.
- [ ] I have the right to submit this under the Apache License 2.0, and every commit carries a DCO sign-off (`git commit -s`).

### Spotlight and Builders Challenge (optional)

- [ ] OK to feature me in spotlights (my name, link and this app). Leave unticked to opt out.
- [ ] Entering the monthly Boltex Builders Challenge (https://sparcle.app/challenge/) with a 15-to-60-second screen recording or GIF captured inside the Boltex desktop app attached above.
