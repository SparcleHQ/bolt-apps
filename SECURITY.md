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
  and permissions from its files and fails an app whose listing understates them. In gallery
  mode (without `--personal`), `lint` scans `bolt-app.json`, `README.md`, `snippets/`,
  `search_engines/` and `utilities/` for secrets (`sensitive_secret`), non-example email
  addresses (`sensitive_email`), and internal or local URLs (`sensitive_internal_url`). `ship`
  and `run` also refuse an app folder that holds a real-looking key or token. Human review
  and Bolt's own checker still catch anything beyond those pattern checks (such as home-folder
  paths in a fixture).
- Community submissions accept tier 1 and tier 2 apps, plus zero-script declarative
  `runtime: live` apps (`--allow-live`) with a non-loopback `https://` or `wss://` endpoint,
  `live.allowed_hosts`, and bounded actions after review. Anything that runs commands, bundles
  scripts, calls local endpoints or gives an AI agent local tools is accepted only after a
  review by Sparcle.
- A person at Sparcle reviews every app before it is merged. "Reviewed by Sparcle" means
  Sparcle checked that version's declared permissions and behaviour. It is not a guarantee.
- What Bolt enforces, and what it does not yet, is listed at
  <https://sparcle.app/docs/extend/security/>.
