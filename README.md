# Boltex Apps

> **Apps built before the kit migration?** See the upgrade steps in [COMPATIBILITY.md](docs/COMPATIBILITY.md#upgrading-apps-built-before-this-change).

Small things people add to [Boltex by Sparcle](https://sparcle.app/boltex/) (formerly Bolt) to do their job faster: a
snippet that cleans a list, a search prefix for a site you use every day, a launcher key
that turns pasted CSV into a Markdown table.

> **Community app submissions are open now.** You can build and submit community apps to
> `apps/` (tier 1, tier 2, and reviewed zero-script declarative `runtime: live` apps with
> `--allow-live`), alongside fixes to the toolkit, kit, examples, and docs under Apache-2.0
> with a Developer Certificate of Origin sign-off (`git commit -s`). Eligible merged apps can
> also enter the [Boltex Builders Challenge](https://sparcle.app/challenge/) ($100/month per
> category from December 2026 through May 2027) and share work in
> [GitHub Discussions](https://github.com/SparcleHQ/bolt-apps/discussions).

## Explore this repository

| Area | What you will find |
|---|---|
| [Gallery](docs/gallery.md) | All example screens, GIF walkthroughs, and how each app is wired |
| [Using Boltex Apps](docs/using-bolt-apps.md) | Installing `.boltpack` files, approving, keyboard shortcuts, and Vault grants inside Boltex |
| [Widget & Feature Index](docs/widgets.md) | Every Boltex pane kind, visual, and capability with its minimum version |
| [Live Apps & Agents (0.1.186+)](docs/live-apps-and-agents.md) | Declarative `runtime: live` dashboards and SSE/ACP/WS agent starters |
| [Local Demo Servers](demo-servers/README.md) | One-command local servers to run `live-pulse-ws`, `live-metrics-http`, `hermes-live`, and `acp-agent-live` |
| [Quickstart & Rules Table](kit/examples/QUICKSTART.md) | Decision tree, four commands, ten hard rules, and platform limits |
| [Anatomy of a Boltex App](docs/anatomy.md) | Which YAML key draws which part of the Boltex launcher and right pane |
| [Roadmap](docs/roadmap.md) | What works today, `0.1.186+` / `1.0+` live support, and d3 plot prototypes |
| [Contributing](CONTRIBUTING.md) | How to submit a community app or fix under Apache-2.0 with DCO sign-off |

## What a Boltex App is

A **Boltex App** (package format `.boltpack`, repo `bolt-apps`) is a small add-on for Boltex that you build as a folder and install as a `.boltpack`. In Boltex (`0.1.185+` / `1.0+`), Settings, Boltex Apps is always visible (no Labs switch required), with local apps under Apps on this device; drag-and-drop a `.boltpack` into chat or the launcher, and press `F6` / `Shift+F6` / `Esc` to move focus between the list and right pane. Earlier builds call the same list Bolt Apps or User Apps (`Settings -> Desktop App -> User Apps`); the schema files keep the older `user-app` name.

Boltex Apps extend what Boltex can do. Start with a snippet or a search prefix. Build an app that
reshapes or recognizes what you paste, then pack it into a `.boltpack`, the main way to install
one. For your own use you can also add a command or script that
returns rows (the [toolkit](toolkit/README.md) packs it with `--personal`); the gallery accepts tier 1
and 2 apps plus zero-script declarative `runtime: live` apps with non-loopback `https://` or
`wss://` endpoints and `live.allowed_hosts` (`--allow-live`), while script and local apps stay
yours. Skills and agents import from Settings, Agents, Import.
Connectors, detectors and compliance packs are for company admins. Every app has a safety tier, so
you know what it can reach before you add it.

### What a personal pack can do to you

Starting in **Boltex 1.0.0**, `runtime: bridge` apps enforce their declared filesystem, network, and environment permissions inside OS-level sandboxes (macOS Seatbelt, Linux Landlock/seccomp/rlimits, and Windows AppContainer/Job Object limits). Earlier `0.1.x` builds show the declared permissions at install time without OS-level sandboxing. Install only code you have inspected, from people you trust.

In this repository:

A Boltex App is a folder under [`apps/`](apps/) holding one or more of the things Boltex can
load, plus a `bolt-app.json` that describes it and carries its tests. It can be packed
into a **Boltpack** (`.boltpack`), the signed file Boltex installs.

| What an app can hold | Folder | What it does |
|---|---|---|
| Snippet | `snippets/` | Text you type as `;key`, with fill-in fields and filters |
| Search engine | `search_engines/` | A prefix that searches a site |
| User App | `utilities/` | A launcher `=key` that reshapes what you paste (`runtime: transform`) or connects declaratively (`runtime: live`) |

Boltex supports more kinds than these (skills, agents, connectors, detectors, compliance
packs). The gallery supports snippets, search engines, transforms, and the opt-in zero-script
declarative `runtime: live` lane (`--allow-live`). See
[Extend Boltex](https://sparcle.app/docs/extend/) for everything Boltex can load today, and [Live Apps and Agents](docs/live-apps-and-agents.md) for declarative `runtime: live` apps and starter packs (`hermes-live`, `acp-agent-live`, `openclaw-live`, `nemoclaw-nim`, `ollama-live`, `live-metrics-http`, `live-pulse-ws`).

## See it in action

### Live apps & agents (0.1.186+)

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr>
<td width="480" valign="top"><img src="docs/images/live-pulse-ws-stream.gif" alt="Preview animation: Bolt launcher running =live-pulse-ws, streaming live WebSocket service latency bars against an SLO line and a throughput area chart with a green Live badge." width="480"></td>
<td valign="top"><strong>Live Pulse WS (<code>=live-pulse-ws</code>)</strong><br><br><strong>0.1.186+</strong> | <code>runtime: live</code> (<code>transport: ws</code>)<br><br>Streams WebSocket service latency telemetry into a stacked bar chart with an SLO limit line, a throughput area chart, and a live table with no local scripts.<br><br><a href="kit/examples/live-pulse-ws">kit/examples/live-pulse-ws</a> | <a href="demo-servers/README.md">demo-servers/README.md</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/hermes-live-chat-widgets.gif" alt="Preview animation: streaming replies from a local ACP WebSocket agent in Bolt chat, then launching Hermes SSE, clicking Run Latency Benchmark on the skills table, and streaming a live utilization gauge (the gauge needs Bolt 0.1.182 or newer) and token latency chart." width="480"></td>
<td valign="top"><strong>ACP &amp; Hermes Live Chat (<code>/acp-agent-live</code>, <code>/hermes-live</code>)</strong><br><br><strong>0.1.186+</strong> | <code>runtime: live</code> (<code>acp</code> and <code>sse</code>)<br><br>Connects Bolt chat directly to a local ACP WebSocket agent or OpenAI-compatible SSE server, rendering interactive tables, charts, and a live gauge (needs Bolt 0.1.182 or newer) inline.<br><br><a href="kit/examples/hermes-live">hermes-live</a> | <a href="kit/examples/acp-agent-live">acp-agent-live</a> | <a href="demo-servers/README.md">demo-servers/README.md</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/channels-live-messaging.gif" alt="Preview animation: opening /channels universal messaging in Bolt, filtering across Channels, and replying inline in #universal-messaging." width="480"></td>
<td valign="top"><strong>Universal Messaging (<code>/channels</code>)</strong><br><br><strong>0.1.186+</strong> | Built-in unified inbox<br><br>Browse messages across iMessage, WhatsApp, Signal, Telegram, and Discord from one keyboard-first Bolt view, filter to channels or people, and reply inline (personal contacts blurred in capture).<br><br><a href="docs/live-apps-and-agents.md">docs/live-apps-and-agents.md</a></td>
</tr>
</table>

These captures are unedited recordings from Bolt 0.1.186 running against local sample endpoints (`live-pulse-ws`, `acp-agent-live`, and `hermes-live`), with personal contacts blurred in `/channels`. Declarative `runtime: live` dashboards (`live-pulse-ws`, `live-metrics-http`) and streaming agent apps (`hermes-live`, `acp-agent-live`) require Bolt `0.1.186` or newer (`min_bolt_version: "0.1.186"`). Run all four starters end-to-end locally with [demo-servers/README.md](demo-servers/README.md), and see [Live Apps and Agents](docs/live-apps-and-agents.md) and the [gallery](docs/gallery.md) for the starter folders.

### Rich 0.1.185 dashboards

Six example apps were dropped into a real Bolt dev build on 2026-11-26 and
drawn there, alongside `=obs` on public demo data. Every picture below is an unedited capture of a real Bolt run, and each
app is a folder you can copy from [`kit/examples/`](kit/examples/).

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr>
<td width="480" valign="top"><img src="docs/images/obs-tabs-walkthrough.gif" alt="Animation: the =obs overview, then its Trend tab and its Alerts tab" width="480"></td>
<td valign="top"><strong>Observability (<code>=obs</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>stack</code>, <code>cards</code>, <code>chart</code>, <code>table</code><br><br>Joins alerts and service health from eight public demo monitoring sources across Overview tiles, a marked Trend chart with limit line, and a filterable Alerts table. See also <a href="kit/examples/tabs-gallery">tabs-gallery</a> and <a href="kit/examples/row-stack-gallery">row-stack-gallery</a>.<br><br><a href="kit/examples/obs">kit/examples/obs</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/inventory-tabs.gif" alt="Animation: the inventory app, Floor tab with its tiles and heat map, then the Reorder tab with the low stock table, then the Movement tab" width="480"></td>
<td valign="top"><strong>Inventory (<code>=inventory</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>cards</code>, <code>heatmap</code> (0.1.182+), <code>table</code> (0.1.184+)<br><br>Floor tab pairs six KPI tiles (ring, meters, sparkline, bullet) with an aisle-by-shelf heat map (0.1.182+), followed by Reorder and Movement tabs.<br><br><a href="kit/examples/inventory">kit/examples/inventory</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/finance-tabs.gif" alt="Animation: the finance app, Overview tab with its tiles, then the Trend tab with the margin ring and the marked line chart, then the Detail tab with the variance table" width="480"></td>
<td valign="top"><strong>Finance P&amp;L (<code>=finance-pnl</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>gauge</code> (0.1.182+), <code>chart</code>, <code>table</code><br><br>Walks Overview tiles, a Trend tab with an operating margin gauge (0.1.182+) and event-marked line charts, and a Detail variance table with bars and tone marks.<br><br><a href="kit/examples/finance-pnl">kit/examples/finance-pnl</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/cloud-cost-overview.png" alt="The cloud cost app, Overview tab: tiles over a savings plan coverage ring and an area chart of the monthly spend by service with a limit line and event marks" width="480"></td>
<td valign="top"><strong>Cloud Cost (<code>=cloud-cost</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>cards</code>, <code>gauge</code> (0.1.182+), <code>chart</code>, <code>table</code><br><br>Tiles for anomalies and cost per order over a savings plan gauge (0.1.182+), marked monthly spend area chart, and per-team spend table.<br><br><a href="kit/examples/cloud-cost">kit/examples/cloud-cost</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/security-posture.png" alt="The security posture app, Posture tab: six tiles over a 20 day median days to fix ring against a 14 day target" width="480"></td>
<td valign="top"><strong>Security Posture (<code>=security-posture</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>cards</code>, <code>gauge</code> (0.1.182+), <code>stack</code><br><br>Posture tab combines six vulnerability and SLA tiles with a 20-day median time-to-fix gauge (0.1.182+) against a 14-day target.<br><br><a href="kit/examples/security-posture">kit/examples/security-posture</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/support-desk-sla.png" alt="The support desk app, SLA tab: a 91 percent SLA ring over a bar chart of SLA met per day against a 95 percent target line" width="480"></td>
<td valign="top"><strong>Support Desk (<code>=support-desk</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>gauge</code> (0.1.182+), <code>chart</code>, <code>table</code><br><br>SLA tab shows a 91 percent compliance gauge (0.1.182+) above a daily SLA bar chart with a 95 percent target line, alongside a filterable open queue table.<br><br><a href="kit/examples/support-desk">kit/examples/support-desk</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/marketing-campaigns-overview.png" alt="The marketing campaigns app, Overview tab: six tiles over a spend by channel chart" width="480"></td>
<td valign="top"><strong>Marketing Campaigns (<code>=marketing-campaigns</code>)</strong><br><br><strong>0.1.185+</strong> | <code>tabs</code>, <code>cards</code>, <code>chart</code> (<code>donut</code>, 0.1.182+)<br><br>Six campaign KPI tiles above a channel spend donut chart (0.1.182+) and weekly ROI trend line.<br><br><a href="kit/examples/marketing-campaigns">kit/examples/marketing-campaigns</a></td>
</tr>
</table>

The tiles, rings, charts, heat maps, tables and tabs in these pictures need Bolt 0.1.182, 0.1.184
or 0.1.185. See which key draws what in
[Anatomy of a Bolt App](docs/anatomy.md), and all screens in the [gallery](docs/gallery.md).

### The first examples

These are older captures of the first examples, taken before the tabs work.

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr>
<td width="480" valign="top"><img src="docs/images/acme-dash-drill-and-back.gif" alt="Animation: =acme-dash drills into a control, shows its detail pane, then goes Back" width="480"></td>
<td valign="top"><strong>Compliance Portal (<code>=acme-dash</code>)</strong><br><br><strong>0.1.181+</strong> | <code>cards</code> (<code>tiles</code>), <code>detail</code>, <code>nav</code><br><br>Drills from overview KPI tiles into individual controls with a detail pane and a one-Enter Back row.<br><br><a href="kit/examples/acme-dash">kit/examples/acme-dash</a></td>
</tr>
<tr>
<td width="480" valign="top"><img src="docs/images/unit-convert-form.png" alt="Launcher showing =unit-convert as a form with Amount, From, To and a Convert button" width="480"></td>
<td valign="top"><strong>Unit Convert (<code>=unit-convert</code>)</strong><br><br><strong>0.1.181+</strong> | Typed form input, <code>detail</code>, copy action<br><br>Accepts structured Amount, From, and To inputs and computes formatted conversions with copyable result rows.<br><br><a href="kit/examples/unit-convert">kit/examples/unit-convert</a></td>
</tr>
</table>

What works today and what we are working on: [roadmap](docs/roadmap.md).

### Coming up

Custom D3 plot widgets (stacked area, treemap, sankey, world map, route arcs, waterfall) are in design and prototype stage only and are **not** shipping in `0.1.186`. We give no dates. See the [roadmap](docs/roadmap.md#d3-plot-prototypes-design-stage-not-in-bolt-yet) for the prototype captures and details.

## Safety tiers

Every app has a tier. The checker works it out from the content and refuses an app that
claims a lower one.

| Tier | Means | In this gallery |
|---|---|---|
| 1 | **Data only.** Text and links: snippets, search engines. | Accepted after the check and a quick human look |
| 2 | **Acts inside Boltex** on what you paste or type, with the permissions it declares shown when you add it. No commands, no network. | Accepted after the check and a quick human look |
| 3 | **Touches your system or the network.** Runs commands, reads files, calls outside services, gives an AI agent tools. | Zero-script declarative `runtime: live` apps (non-loopback `https://` or `wss://` endpoint, `live.allowed_hosts`, bounded actions) can be linted and packed for the community lane with `--allow-live` and **Reviewed by Sparcle**. Script, `bridge`, `http_local` and loopback apps stay personal (`--personal`) or approved inside your own company. |

**Reviewed by Sparcle** means Sparcle checked this version's declared permissions and
behaviour. It is not a guarantee.

A company's device settings win over any app, on macOS and Windows; Linux has no managed
device policy yet. An admin can allow only approved apps.

## Installing an app

When the gallery opens, you will add an app from Boltex or from
[sparcle.app](https://sparcle.app/docs/extend/gallery/). Until then you can copy an app by
hand:

- **Snippet:** Settings, Search & Commands, Snippets, Add snippet; paste the `content`.
- **Search engine:** Settings, Search & Commands, Search Engines, Add engine.
- **User App, main route (a pack):** pack the app (`./bolt-apps pack <folder>`, or `--personal`
  for your own tier 3 app) and drop the `.boltpack` on the Boltex launcher or Boltex Apps. Boltex shows
  what the app can do and asks you to confirm.
- **User App, for your own apps (a plain file):** Open Settings, then Desktop App. If User Apps is
  hidden, switch Settings to Advanced. Under User Apps, click Open folder, save the `.yaml` there,
  and click Reload.
  If the app says Needs approval, expand its row, choose Review and accept, and review
  the files before clicking Accept. Boltex (`0.1.181+`) shows this step for a manually installed
  transform such as [CSV to Markdown](apps/csv-to-markdown).

## Toolkit: build your own

The [`toolkit/`](toolkit/) folder holds `bolt-apps`, a small command that scaffolds an app from a
working template, lints it, signs it and packs it into a `.boltpack` you can drop on Boltex. No
account and no dependencies; see [toolkit/README.md](toolkit/README.md).

```
./bolt-apps new my-app --type transform
./bolt-apps lint apps/my-app
./bolt-apps keygen
./bolt-apps pack apps/my-app
```

For apps that run a script (not accepted in the gallery), the [authoring kit](kit/) and its [design](docs/kit-design.md) take care of formatting, row structure and JSON output.

### A rich app for a web API, in minutes

Short version: [kit/examples/QUICKSTART.md](kit/examples/QUICKSTART.md) (decision tree, four commands, ten rules). What works and what does not: [CAPABILITIES.md](kit/examples/CAPABILITIES.md). In this README `bolt-apps` means `./bolt-apps`, run from the root of the clone.

Needs Node 18+ and Python 3.9+. Want tiles, drill down with Back, a detail panel, a cache and plain error rows for a web API? Copy
[`kit/examples/portal-template`](kit/examples/portal-template), make a copy with `bolt-apps new` (it renames every file for your app; pick a distinctive app id, since two authors who both ship `weather` still collide), change data in
`scripts/my-app__config.json` and `scripts/my-app__fixtures.json`, generate the YAML, then check and pack it for yourself:

```
./bolt-apps new portal-template my-app --dir ~/my-apps
# edit ~/my-apps/my-app/scripts/my-app__config.json and fixtures.json, then regenerate the app file:
./bolt-apps regen ~/my-apps/my-app
# (an old app that holds its own engine copy can still run: cd ~/my-apps/my-app && python3 scripts/my-app__engine.py --emit-yaml > utilities/my-app.yaml;
# ./bolt-apps upgrade-kit ~/my-apps/my-app moves it to the thin form, or new --full makes a copy that runs that way)
./bolt-apps run ~/my-apps/my-app --sample
./bolt-apps ship ~/my-apps/my-app
```

Drop the `.boltpack` on the Boltex launcher or Boltex Apps; Boltex shows the review card (it rates a personal app high risk and says the pack is self-signed: both expected; install it), then Boltex's own "Install an unverified Bolt pack?" dialog (click Install). Then open Settings, Boltex Apps (builds before `0.1.185`: Settings, Desktop App, User Apps), expand the app and click Review and accept; every reship needs that again. `ship` raises the version each time (Boltex refuses a pack that is not newer than the installed one) and keeps one signing key. This personal pack is how a rich app ships: it runs a script and calls the network (tier 3), so the gallery does not take it.
[`kit/examples/acme-dash`](kit/examples/acme-dash) shows the same template with 8 views and three levels.
Walkthrough with the row formats: <https://sparcle.app/docs/extend/rich-apps/>. Agents: [AGENTS.md](AGENTS.md) section 4c.

**Compatibility:** older apps keep working in newer Boltex releases. An older build refuses a whole pack that uses a newer widget. Read [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) before you hand out a pack that uses a new widget.

**Cold-agent run (manual):** `make cold-agent` (needs `COLD_AGENT_CMD`) gives a fresh agent only the public docs and a task, then runs lint, check and verify on what it built. It needs a live agent, so CI does not run it; CI runs only its offline checker on a good and a bad sample app. See [scripts/cold-agent.sh](scripts/cold-agent.sh).

## Contributing

Community app pull requests to `apps/` and fixes to the toolkit, kit, examples and docs are open now:

1. Build the app in Boltex with made-up data.
2. Run `./bolt-apps lint apps/<id> --json` and `./bolt-apps verify apps/<id>` (see [CHECKER.md](CHECKER.md); pass `--allow-live` for declarative `runtime: live` apps).
3. Open a pull request using the template, with a 15-to-60-second screen recording or GIF if entering the [Boltex Builders Challenge](https://sparcle.app/challenge/), and sign off every commit (`git commit -s`).

Read [CONTRIBUTING.md](CONTRIBUTING.md) if you are a person and [AGENTS.md](AGENTS.md) if
you are an AI coding agent.

## Credit for authors

Every merged gallery app earns permanent author credit:

- your name and link on the app's card and on Bolt's install screen;
- an author profile with the apps you made;
- badges, such as first app, Reviewed by Sparcle, and community favourite;
- an "added N times" count;
- a monthly spotlight, only if you tick the consent box in your pull request.

Thumbs-up reactions and counts are recognition only. Nothing depends on them. Eligible merged apps may also enter the time-limited [Boltex Builders Challenge](https://sparcle.app/challenge/) ($100/month per category from December 2026 through May 2027), governed by the published rules and terms.

## Community

- **Vote** with a thumbs-up on an app's pull request or its tracking issue.
- **Talk** in GitHub Discussions: Ideas, Show and tell, Q&A, Reviews.
- **Ranking:** `RANKING.md` and `INDEX.json` are generated by a workflow from reactions and
  gallery fetch counts. They are not in the repository yet. They hold no personal data and
  decide nothing.

## Security

Do not report a security problem in a public issue. See [SECURITY.md](SECURITY.md).

## Legal

[Licence](LICENSE) (Apache 2.0) and [NOTICE](NOTICE), [third-party notices](THIRD-PARTY-NOTICES.md)
for the data the examples show, [privacy of this repository](PRIVACY.md), [trademarks](TRADEMARKS.md),
and [legal notes](docs/LEGAL.md) (as is, no safety use). Company policies:
[privacy](https://sparcle.app/privacy/) and [terms](https://sparcle.app/terms/). The Apache licence
covers this repository, not the Boltex application.

**Apps you build:** this repository is Apache-2.0 open source and contributions to the toolkit, kit, examples and docs are welcome under the same licence (DCO sign-off), including community apps submitted to `apps/`. An app you build with it is yours: you choose its licence (open source, internal or commercial). If you copy kit or engine code into your app, keep the Apache-2.0 notice (a copy of the LICENSE file) with that code. Boltex by Sparcle, the desktop application, is proprietary and is not part of this repo; apps Sparcle ships inside Boltex are Sparcle's unless their folder says otherwise. More in [legal notes](docs/LEGAL.md).

## Licence

[Apache License 2.0](LICENSE). Contributions are made under the same licence, with a
[Developer Certificate of Origin](https://developercertificate.org/) sign-off on every
commit; see [CONTRIBUTING.md](CONTRIBUTING.md).
