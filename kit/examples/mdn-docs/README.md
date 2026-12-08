# MDN Web Docs

Live search against MDN Web Docs API with entity preview summary, slug, locale, and instant doc links.

**Live source:** developer.mozilla.org (/api/v1/search). No API key required.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/mdn-docs --personal
./bolt-apps check kit/examples/mdn-docs
./bolt-apps pack kit/examples/mdn-docs --personal --version 1.2.0 --out ../mdn-docs-1.2.0.boltpack
./bolt-apps verify ../mdn-docs-1.2.0.boltpack
```

## Live test
```sh
# needs-network
./bolt-apps run kit/examples/mdn-docs -- fetch
```
