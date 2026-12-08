# EDGAR & FX Brief

Live SEC EDGAR XBRL company facts combined with Frankfurter ECB foreign exchange rates in a collapsible JSON tree.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/edgar-fx --personal
./bolt-apps check kit/examples/edgar-fx
./bolt-apps pack kit/examples/edgar-fx --personal --version 1.2.0 --out ../edgar-fx-1.2.0.boltpack
./bolt-apps verify ../edgar-fx-1.2.0.boltpack
```
