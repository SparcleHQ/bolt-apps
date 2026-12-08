# OSS Code Search

Live grep.app global OSS code search (with optional `GITHUB_TOKEN` in `~/.config/code-search/.env` for GitHub Code Search), displaying file metadata beside syntax-highlighted snippets.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/code-search --personal
./bolt-apps check kit/examples/code-search
./bolt-apps pack kit/examples/code-search --personal --version 1.2.0 --out ../code-search-1.2.0.boltpack
./bolt-apps verify ../code-search-1.2.0.boltpack
```
