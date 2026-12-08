# Med & Trial Lookup

Live multi-source clinical reference stitching openFDA SPL drug labels, FAERS reaction counts, and ClinicalTrials.gov v2 studies. Optional `OPENFDA_API_KEY` in `~/.config/med-lookup/.env`.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/med-lookup --personal
./bolt-apps check kit/examples/med-lookup
./bolt-apps pack kit/examples/med-lookup --personal --version 1.2.0 --out ../med-lookup-1.2.0.boltpack
./bolt-apps verify ../med-lookup-1.2.0.boltpack
```
