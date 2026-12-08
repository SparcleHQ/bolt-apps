# Recipe Hunt

Live TheMealDB recipe search returning cuisine, category, ingredient measurements, cooking instructions, and video links.

**Live source:** www.themealdb.com (/api/json/v1/1/search.php). No API key required.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/recipe-hunt --personal
./bolt-apps check kit/examples/recipe-hunt
./bolt-apps pack kit/examples/recipe-hunt --personal --version 1.2.0 --out ../recipe-hunt-1.2.0.boltpack
./bolt-apps verify ../recipe-hunt-1.2.0.boltpack
```

## Live test
```sh
# needs-network
./bolt-apps run kit/examples/recipe-hunt -- pasta
```
