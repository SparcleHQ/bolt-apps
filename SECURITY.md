# Security

## Reporting a problem

Do **not** open a public issue, pull request or discussion for a security problem, in
Boltex by Sparcle (formerly Bolt) or in any app here.

Email **security@sparcle.app**. Scope, response times and safe harbour are in our
[vulnerability disclosure policy](https://sparcle.app/trust/vulnerability-disclosure/).

## Bug Bounty (6-month program, Policy v0.6)

From December 2026 through May 2027, Sparcle runs a focused, **tool-agnostic** bug bounty on Boltex's security boundaries (1.0.4+):

- **P0 Critical ($250 to $500):** Core Boltex desktop, runtime, and gateway security boundaries: User Apps OS sandbox escape (Seatbelt, Landlock/seccomp, AppContainer), Vault or Keychain secret extraction, remote code execution via `.boltpack` or deep link, or server-side structural bypass of enabled local PII masking / egress enforcement leaking raw secrets to a cloud model. Browser-extension-only issues are not eligible for P0.
- **P1 High ($100 to $150):** Core local API or IPC capability bypass, browser-extension bridge authentication bypass (excluding local-CA or already-compromised-device attacks), SSRF or redirect bypass across URL validators, quota/rate-budget bypass, or structural bypass of enabled Shadow-IT upload or egress enforcement affecting normal honest-user workflows on core supported AI hosts (verified end-to-end against an unmodified paired latest release). Third-party SPA DOM/selector quirks and site-specific extractor edge cases are P2 Hall of Fame only.
- **P2 Medium / P3 Low:** Hall of Fame credit on [sparcle.app/trust/vulnerability-disclosure](https://sparcle.app/trust/vulnerability-disclosure/) and in release notes (no cash payout for P2/P3).

Awards are capped at **$250 per-researcher monthly**, **$500 total program monthly**, and a **$3,000 total 6-month ceiling**, with no rollover of unused monthly funds or closed-period reports. Each researcher may have at most **2 open reports** in triage at a time, and every submission requires manual end-to-end verification plus a **15-to-60-second screen recording or single runnable end-to-end PoC script** against the latest shipped, unmodified, paired deployment. Zero tolerance for unverified AI-generated slop, fabricated PoCs, raw scanner dumps, report-splitting, or marketing-site header/DNS reports. Keep scripted testing against Sparcle-owned systems at or below 5 req/s with header `X-Security-Researcher: <handle>`. See full rules and current pool status at [sparcle.app/trust/vulnerability-disclosure](https://sparcle.app/trust/vulnerability-disclosure/).

Examples of what to report privately:

- an app that does more than its listing says, or hides a permission from the checker;
- a way to get an app past the checker or the review;
- a secret or real personal data that was merged by mistake;
- a flaw in how Boltex verifies, installs or runs a Boltpack.

## How apps here are checked

- The toolkit in this repository (`./bolt-apps lint` and `verify`) recomputes an app's tier
  and permissions from its files and fails an app whose listing understates them. In gallery
  mode (without `--personal`), `lint` scans `bolt-app.json`, `README.md`, `snippets/`,
  `search_engines/` and `utilities/` for secrets (`sensitive_secret`), non-example email
  addresses (`sensitive_email`), and internal or local URLs (`sensitive_internal_url`). `ship`
  and `run` also refuse an app folder that holds a real-looking key or token. Human review
  and Boltex's own checker still catch anything beyond those pattern checks (such as home-folder
  paths in a fixture).
- Community submissions accept tier 1 and tier 2 apps, plus zero-script declarative
  `runtime: live` apps (`--allow-live`) with a non-loopback `https://` or `wss://` endpoint,
  `live.allowed_hosts`, and bounded actions after review. Anything that runs commands, bundles
  scripts, calls local endpoints or gives an AI agent local tools is accepted only after a
  review by Sparcle.
- A person at Sparcle reviews every app before it is merged. "Reviewed by Sparcle" means
  Sparcle checked that version's declared permissions and behaviour. It is not a guarantee.
- What Boltex enforces, and what is planned next, is listed at
  <https://sparcle.app/docs/extend/security/>.
