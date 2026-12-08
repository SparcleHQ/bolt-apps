# Flight Radar

Live OpenSky ADS-B aircraft traffic plotted onto a dark ATC radar-scope PNG beside FAA/NOAA METAR flight rules for any major airport or city (needs Bolt 182). No API key required.

**Sources:** `opensky-network.org`, `aviationweather.gov`, `geocoding-api.open-meteo.com`, and optional `AVIATIONSTACK_API_KEY` via `~/.config/flight-watch/.env`.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/flight-watch --personal
./bolt-apps check kit/examples/flight-watch
./bolt-apps pack kit/examples/flight-watch --personal --version 1.2.0 --out ../flight-watch-1.2.0.boltpack
./bolt-apps verify ../flight-watch-1.2.0.boltpack
```

## Notes
- Requires `"min_bolt_version": "0.1.182"` in `bolt-app.json` for `entity_preview` `hero` images.
- Live radar check (requires network):
```sh
# needs-network
python3 scripts/flight-watch__app.py SFO
```
