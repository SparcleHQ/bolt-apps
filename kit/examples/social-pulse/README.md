# Social Pulse

Live Bluesky public post search (with optional `X_BEARER_TOKEN` in `~/.config/social-pulse/.env` for X API v2) rendered as Markdown cards.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/social-pulse --personal
./bolt-apps check kit/examples/social-pulse
./bolt-apps pack kit/examples/social-pulse --personal --version 1.2.0 --out ../social-pulse-1.2.0.boltpack
./bolt-apps verify ../social-pulse-1.2.0.boltpack
```
