# OSS Repo Radar

Live GitHub repository search ranked by stars with language, SPDX license, fork/issue counts, and repo summary.

**Live source:** api.github.com (/search/repositories). No API key required.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/oss-radar --personal
./bolt-apps check kit/examples/oss-radar
./bolt-apps pack kit/examples/oss-radar --personal --version 1.2.0 --out ../oss-radar-1.2.0.boltpack
./bolt-apps verify ../oss-radar-1.2.0.boltpack
```

## Live test
```sh
# needs-network
./bolt-apps run kit/examples/oss-radar -- fzf
```
