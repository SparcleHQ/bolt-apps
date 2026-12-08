# Community Thread Pulse

Live Lemmy public thread search (with optional `REDDIT_ACCESS_TOKEN` in `~/.config/reddit-pulse/.env` for Reddit OAuth) rendered in Markdown.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/reddit-pulse --personal
./bolt-apps check kit/examples/reddit-pulse
./bolt-apps pack kit/examples/reddit-pulse --personal --version 1.2.0 --out ../reddit-pulse-1.2.0.boltpack
./bolt-apps verify ../reddit-pulse-1.2.0.boltpack
```
