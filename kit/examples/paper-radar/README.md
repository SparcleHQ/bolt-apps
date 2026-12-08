# Paper Radar

Live OpenAlex scholarly works search returning publication year, citations, venue, open-access URL, and copyable DOI.

**Live source:** api.openalex.org (/works). No API key required.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/paper-radar --personal
./bolt-apps check kit/examples/paper-radar
./bolt-apps pack kit/examples/paper-radar --personal --version 1.2.0 --out ../paper-radar-1.2.0.boltpack
./bolt-apps verify ../paper-radar-1.2.0.boltpack
```

## Live test
```sh
# needs-network
./bolt-apps run kit/examples/paper-radar -- attention
```
