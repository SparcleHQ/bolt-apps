<!--
The gallery of community apps is not open yet. Pull requests to the toolkit, kit, examples,
demo servers, or docs are welcome now; pull requests that add a new app to apps/ are closed
until the gallery opens (see README.md and CONTRIBUTING.md). Sign off every commit: git commit -s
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

## Path 2: Community app submission (`apps/`, once the gallery opens)

<!-- App submissions to apps/ are closed until the community gallery opens. -->

### App

- **Id:** `apps/<id>`
- **Kind:** <!-- snippet / search engine / User App (transform); list each one -->
- **Tier:** <!-- 1 data only, 2 acts inside Bolt. Tier 3 is not accepted from the community. -->
- **Permissions:** <!-- exactly as in bolt-app.json, e.g. reads_clipboard, copies_to_clipboard -->

### What it does and what it saves

<!-- One or two sentences. Who is it for? What do they do by hand today? -->

### Checker output

<!-- Paste the full output of: bolt-apps check apps/<id>
     Until check is published for snippets, search engines and transforms (it exits 2 and says so),
     paste the output of: bolt-apps lint apps/<id> --json  and  bolt-apps verify apps/<id> -->

```
```

### Confirm

- [ ] Every sample and test uses made-up data only (`@example.com`, `ACME-123`). No real names, emails, keys, tokens or internal links.
- [ ] `bolt-apps check` passes with no errors (until it is published for this kind of app: `lint` and `verify` pass with no errors).
- [ ] Every content file has a test that fails when the app is wrong.
- [ ] If this app is based on another, `derived_from` names it and its author keeps credit.
- [ ] I have the right to submit this under the Apache License 2.0, and every commit carries a DCO sign-off (`git commit -s`).

### Spotlight (optional)

- [ ] OK to feature me in spotlights (my name, link and this app). Leave unticked to opt out.
