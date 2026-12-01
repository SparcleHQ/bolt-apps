# Bolt Apps authoring kit

Write the data and the wiring; the kit does the formatting, the row structure and the JSON.

- `python/bolt_app_kit/`: the Python library (standard library only, 3.9+).
- `schema/row.schema.json`: the language-neutral row contract. `schema/gen-icons.mjs` generates the icon list from the launcher source.
- `conformance/cases.json`: inputs and expected outputs any implementation must pass.
- `examples/portal-template/`: the copy-and-edit template for an app that shows a web API (config.json, fixtures, a generic engine). `examples/acme-dash/` is the public example built from it.
- `examples/system-glance/`: a small app built with the kit, with fixtures and goldens for `bolt-apps check`.

Start here: [examples/QUICKSTART.md](examples/QUICKSTART.md) (the quick path and the one rules table), [examples/CAPABILITIES.md](examples/CAPABILITIES.md) (what works), and [docs/widgets.md](../docs/widgets.md) (version-tagged widget index). Live `0.1.186` preview: [docs/live-apps-and-agents.md](../docs/live-apps-and-agents.md) and [demo-servers/README.md](../demo-servers/README.md). Installing and using apps in Bolt: [docs/using-bolt-apps.md](../docs/using-bolt-apps.md). Design: [docs/kit-design.md](../docs/kit-design.md). Tool: [toolkit/README.md](../toolkit/README.md).

Script apps are tier 3, which the gallery does not accept, so the example lives here and not under `apps/`.
