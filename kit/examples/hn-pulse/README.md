# HN Pulse

Live Hacker News Algolia search returning ranked stories with points, comment counts, authors, and Markdown discussion links.

**Live source:** hn.algolia.com (/api/v1/search). No API key required.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/hn-pulse --personal
./bolt-apps check kit/examples/hn-pulse
./bolt-apps pack kit/examples/hn-pulse --personal --version 1.2.0 --out ../hn-pulse-1.2.0.boltpack
./bolt-apps verify ../hn-pulse-1.2.0.boltpack
```

## Live test
```sh
# needs-network
./bolt-apps run kit/examples/hn-pulse -- rust
```
