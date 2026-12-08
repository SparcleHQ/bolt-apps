# Diet & Nutrition Search

Live Open Food Facts lookup showing Nutri-Score, NOVA processing group, macros per 100g, allergens, and ingredient list.

**Live source:** world.openfoodfacts.org (/cgi/search.pl). No API key required.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/diet-check --personal
./bolt-apps check kit/examples/diet-check
./bolt-apps pack kit/examples/diet-check --personal --version 1.2.0 --out ../diet-check-1.2.0.boltpack
./bolt-apps verify ../diet-check-1.2.0.boltpack
```

## Live test
```sh
# needs-network
./bolt-apps run kit/examples/diet-check -- oats
```
