# Security

## Reporting a problem

Do **not** open a public issue, pull request or discussion for a security problem, in
Bolt or in any app here.

Email **security@sparcle.app**. Scope, response times and safe harbour are in our
[vulnerability disclosure policy](https://sparcle.app/trust/vulnerability-disclosure/).

Examples of what to report privately:

- an app that does more than its listing says, or hides a permission from the checker;
- a way to get an app past the checker or the review;
- a secret or real personal data that was merged by mistake;
- a flaw in how Bolt verifies, installs or runs a Boltpack.

## How apps here are checked

- The toolkit in this repository (`./bolt-apps lint` and `verify`) recomputes an app's tier
  and permissions from its files and fails an app whose listing understates them. `ship` and
  `run` refuse an app folder that holds a real-looking key or token. Nothing yet scans an app's
  files for personal data, such as an email address or a home-folder path in a fixture, and
  `lint` and `verify` do not scan for secrets. A scan is planned; until it exists, the review
  below is what catches them. The codes `sensitive_secret`, `sensitive_email` and
  `sensitive_internal_url` in CHECKER.md belong to Bolt's own checker; this toolkit does not emit them.
- Only tier 1 and tier 2 apps are accepted from the community. Anything that runs
  commands, reads files, calls the network or gives an AI agent tools is accepted only
  after a review by Sparcle.
- A person at Sparcle reviews every app before it is merged. "Reviewed by Sparcle" means
  Sparcle checked that version's declared permissions and behaviour. It is not a guarantee.
- What Bolt enforces, and what it does not yet, is listed at
  <https://sparcle.app/docs/extend/security/>.
