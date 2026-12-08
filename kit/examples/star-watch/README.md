# Star Watch

Computes a live all-sky star planisphere PNG, constellation highlights, Moon phase, visible planets, cloud seeing forecast, and ISS telemetry for any city, rendered in the preview pane (needs Bolt 182). No API key required.

**Sources:** `geocoding-api.open-meteo.com`, `api.open-meteo.com`, and `api.wheretheiss.at` plus pure-Python J2000 astronomical calculations.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/star-watch --personal
./bolt-apps check kit/examples/star-watch
./bolt-apps pack kit/examples/star-watch --personal --version 1.2.0 --out ../star-watch-1.2.0.boltpack
./bolt-apps verify ../star-watch-1.2.0.boltpack
```

## Notes
- Requires `"min_bolt_version": "0.1.182"` in `bolt-app.json` for `entity_preview` `hero` images.
- Live sky query (requires network):
```sh
# needs-network
python3 scripts/star-watch__app.py Tokyo
```
