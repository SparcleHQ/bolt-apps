# Account Intel

Live parallel B2B account dossier using Google DNS-over-HTTPS SaaS fingerprinting, RDAP registration history, HN Algolia mentions, and optional `BRAVE_API_KEY`.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/account-intel --personal
./bolt-apps check kit/examples/account-intel
./bolt-apps pack kit/examples/account-intel --personal --version 1.2.0 --out ../account-intel-1.2.0.boltpack
./bolt-apps verify ../account-intel-1.2.0.boltpack
```
