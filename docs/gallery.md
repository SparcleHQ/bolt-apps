# See it in action

_Generated from `docs/gallery.json` and `kit/examples/capabilities.json` by `scripts/build-gallery.mjs`: edit the JSON, not this file._

> See [Anatomy of a Bolt App](anatomy.md) for the call-out key, [Widgets Reference](widgets.md) for every widget kind and Bolt version, and the 76 second video on the site: [sparcle.app/docs/extend/rich-apps](https://sparcle.app/docs/extend/rich-apps).

Bolt screens for each example app. Most of the pictures are unedited captures of a real Bolt running the example on its own sample data; three are drawn by Bolt's own pane renderer from the same sample data, and each of those entries says so. Sample data is labelled in the pictures (SAMPLE chips or rows). Each entry names the example folder under `kit/examples/` and the row in [`kit/examples/capabilities.json`](../kit/examples/capabilities.json).

## Contents

1. [Live streaming and agent apps (0.1.186 preview)](#live-streaming-and-agent-apps-01186-preview) (2)
2. [Rich multi-tab dashboards (0.1.185)](#rich-multi-tab-dashboards-01185) (13)
3. [Interactive panes, drilling and forms](#interactive-panes-drilling-and-forms) (11)
4. [Install and authoring flow](#install-and-authoring-flow) (2)

## Live streaming and agent apps (0.1.186 preview)

Declarative `runtime: live` apps streaming over WebSockets or SSE on Bolt dev builds (preview, not in a public Bolt release yet).

### Live WebSocket dashboard (preview, coming soon)

<img src="images/live-pulse-ws-stream.gif" alt="Preview animation: Bolt launcher running =live-pulse-ws, streaming live WebSocket service latency bars against an SLO line and a throughput area chart with a green Live badge." width="720">

Preview (coming in Bolt 0.1.186, not in a public release yet): an unedited capture of a Bolt dev build streaming live WebSocket telemetry from a local sample server into a stacked latency bar chart with an SLO limit line, a throughput area chart and a live table, with no scripts.

- Example: [`live-pulse-ws`](../kit/examples/live-pulse-ws)
- Capability row: `pane.stack` (0.1.184), `widget.chart` (0.1.181), `widget.table` (0.1.181), `pane.chart_limit_marker` (0.1.184), `pane.table_bars_mark` (0.1.184)
- How to get this: Copy `kit/examples/live-pulse-ws`; uses `runtime: live` with `transport: ws` and `kind: stack`.

### Live ACP and SSE agent chat with interactive widgets (preview, coming soon)

<img src="images/hermes-live-chat-widgets.gif" alt="Preview animation: streaming replies from a local ACP WebSocket agent in Bolt chat, then launching Hermes SSE, clicking Run Latency Benchmark on the skills table, and streaming a live utilization gauge (the gauge needs Bolt 0.1.182 or newer) and token latency chart." width="720">

Preview (coming in Bolt 0.1.186, not in a public release yet): an unedited capture of a Bolt dev build streaming replies from a local ACP WebSocket agent and switching to /hermes-live over SSE, then clicking Run Latency Benchmark on the skills table to stream a live utilization gauge (needs Bolt 0.1.182 or newer) and token latency chart in chat.

- Example: [`hermes-live`](../kit/examples/hermes-live)
- Capability row: `widget.gauge` (0.1.182), `widget.chart` (0.1.181), `widget.table` (0.1.181)
- How to get this: Copy `kit/examples/hermes-live` (SSE chat) or `kit/examples/acp-agent-live` (ACP WebSocket chat).

## Rich multi-tab dashboards (0.1.185)

Multi-tab and stacked dashboards combining KPI tiles, gauges (`0.1.182`+), heatmaps (`0.1.182`+), marked charts, and bar/tone tables.

### Tiles over a bin fill heat map

<table width="100%"><tr><td width="50%" valign="top"><img src="images/inventory-floor.png" alt="The inventory app, Floor tab: tabs Floor, Reorder 16 and Movement above six tiles (bin fill 70 percent, stock value 85 k, below reorder 16, average cover 21 days, fill rate 97.4 percent, dock to stock 6.2 hours) and a bin fill heat map by aisle and shelf, from Shelf 1 to Shelf 6 of Aisle 1 to Aisle 4, each cell in a blue step." width="440"></td><td width="50%" valign="top"><img src="images/inventory-tabs.gif" alt="Animation: the inventory app, Floor tab with its tiles and heat map, then the Reorder tab with the low stock table, then the Movement tab." width="440"></td></tr></table>

The inventory app, Floor tab: six tiles (bin fill, stock value, below reorder, average cover, fill rate, dock to stock) over a bin fill heat map by aisle and shelf, then the Reorder tab as a low stock table with bars and marks. The heat map needs Bolt 0.1.182 or newer, the tile visuals and the table bars 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.

- Example: [`inventory`](../kit/examples/inventory)
- Capability row: `widget.heatmap` (0.1.182), `widget.cards` (0.1.181), `pane.tile_visuals` (0.1.184), `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/inventory`; the Floor tab is a `kind: stack` with a `kind: cards` child and a `kind: heatmap` child (0.1.182).

### A margin ring, a marked trend and the numbers

<table width="100%"><tr><td width="50%" valign="top"><img src="images/finance-pnl-trend.png" alt="The finance app, Trend tab: a 20.8 percent operating margin gauge (the gauge pane needs Bolt 0.1.182 or newer) and a line chart of operating margin by month with a plan line and the Price, Freeze and FX marks." width="440"></td><td width="50%" valign="top"><img src="images/finance-tabs.gif" alt="Animation: the finance app, Overview tab with its tiles, then the Trend tab with the margin ring and the marked line chart, then the Detail tab with the variance table." width="440"></td></tr></table>

The finance app, Trend tab: the operating margin as a gauge, then the margin by month as a line against a plan line with the Price, Freeze and FX marks, then the revenue run rate as an area chart. The animation walks the Overview tiles, this Trend tab and the Detail table. The gauge pane needs Bolt 0.1.182 or newer, the chart limit line and the marks 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.

- Example: [`finance-pnl`](../kit/examples/finance-pnl)
- Capability row: `widget.gauge` (0.1.182), `widget.chart` (0.1.181), `pane.chart_limit_marker` (0.1.184), `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/finance-pnl`; the Trend tab is a `kind: stack` with a `kind: gauge` child (0.1.182) and two `kind: chart` children, one of them with `limit` and `marker`.

### A variance table with bars and marks

<img src="images/finance-pnl-detail.png" alt="The =finance-pnl Detail tab: a table of the twelve business units with the revenue of each as a bar, the variance against plan and a tone mark per row." width="720">

The finance app, Detail tab: the twelve business units with the revenue of each as a bar, the variance against plan and a tone mark per row. The table bars and the marks need Bolt 0.1.184 or newer and the tabs 0.1.185. The picture is an unedited capture of a real Bolt running this example on its sample data.

- Example: [`finance-pnl`](../kit/examples/finance-pnl)
- Capability row: `widget.table` (0.1.181), `pane.table_bars_mark` (0.1.184), `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/finance-pnl`; the Detail tab table gives one column `bars` and one column `mark`.

### A queue table with bars and marks, then an SLA ring

<table width="100%"><tr><td width="50%" valign="top"><img src="images/support-desk-volume.png" alt="The support desk app, Queue tab: tiles for the team rating and the oldest open ticket, a filter box, then a table of the open tickets with the age of each as a bar and a tone mark for the SLA state." width="440"></td><td width="50%" valign="top"><img src="images/support-desk-sla.png" alt="The support desk app, SLA tab: a 91 percent SLA gauge (the gauge pane needs Bolt 0.1.182 or newer) over a bar chart of SLA met per day against a 95 percent target line, with the days it slipped marked." width="440"></td></tr></table>

The support desk app, Queue tab: the team rating and the oldest open ticket as tiles, a filter box, then the open tickets with the age of each as a bar and a tone mark for the SLA state. The SLA tab then shows the week at 91 percent as a gauge with the 85 percent floor under it, then SLA met per day as bars against a 95 percent target line with the days it slipped marked. The gauge pane needs Bolt 0.1.182 or newer, the chart limit line and the marks 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.

- Example: [`support-desk`](../kit/examples/support-desk)
- Capability row: `widget.gauge` (0.1.182), `widget.chart` (0.1.181), `pane.chart_limit_marker` (0.1.184), `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/support-desk`; the SLA tab is a `kind: stack` with a `kind: gauge` child (0.1.182) and a bar `kind: chart` with `limit` and `marker`.

### Tiles, a spend chart and tables

<img src="images/marketing-campaigns-overview.png" alt="The =marketing-campaigns Overview tab: tabs Overview, Campaigns, Creatives and Watch above six tiles (spend 555 k, ROI 194 percent, conversions 19808, budget used 72 percent, click rate 2.9 percent, cost per sale 28 USD) and a donut chart of spend by channel (the donut chart needs Bolt 0.1.182 or newer)." width="720">

The marketing campaigns app, Overview tab: spend, ROI, conversions, budget used, click rate and cost per sale as tiles, then spend by channel as a donut chart, then weekly spend as a line against the weekly average with the events marked. The donut chart needs Bolt 0.1.182 or newer and the tabs 0.1.185. The picture is an unedited capture of a real Bolt running this example on its sample data.

- Example: [`marketing-campaigns`](../kit/examples/marketing-campaigns)
- Capability row: `widget.cards` (0.1.181), `widget.chart_182` (0.1.182), `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/marketing-campaigns`; the Overview tab is a `kind: stack` with a `kind: cards` child and two `kind: chart` children, one of them with `type: donut` (0.1.182).

### A savings ring, a spend chart and a teams table

<table width="100%"><tr><td width="50%" valign="top"><img src="images/cloud-cost-overview.png" alt="The cloud cost app, Overview tab: tiles for the anomalies and the cost per order, a 71 percent savings plan coverage gauge (the gauge pane needs Bolt 0.1.182 or newer) over the 60 percent floor, then an area chart of the monthly spend by service with a limit line and the SageMaker launch and savings plan budget marks." width="440"></td><td width="50%" valign="top"><img src="images/cloud-cost-teams.png" alt="The cloud cost app, Teams tab: tiles for the teams that spend the money and a table of the spend of each as a bar, the share of the budget used and a tone mark per team." width="440"></td></tr></table>

The cloud cost app, Overview tab: the anomalies and the cost per order as tiles, the savings plan coverage as a gauge at 71 percent over the 60 percent floor, then the monthly spend by service as an area chart with the limit line and the SageMaker launch and savings plan budget marks. The Teams tab then shows the teams that spend the money, with the spend of each as a bar and a tone mark for the ones over budget. The gauge pane needs Bolt 0.1.182 or newer, the chart limit line and the marks 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.

- Example: [`cloud-cost`](../kit/examples/cloud-cost)
- Capability row: `widget.table` (0.1.181), `pane.table_bars_mark` (0.1.184), `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/cloud-cost`; the Teams tab table gives one column `bars` and one column `mark`.

### A fix time ring with a target

<img src="images/security-posture.png" alt="The =security-posture Posture tab: tabs Posture, Findings 24 and Trend above six tiles (open findings 30, critical open 2, past SLA 4, fixed this week 11, fixed within SLA 87 percent, scan coverage 94 percent) and a 20 day median days to fix gauge (the gauge pane needs Bolt 0.1.182 or newer) against a 14 day target." width="720">

The security posture app, Posture tab: open findings, critical open, past SLA, fixed this week, fixed within SLA and scan coverage as six tiles, then the median days to fix as a gauge at 20 days against the 14 day target. The gauge pane needs Bolt 0.1.182 or newer and the tabs 0.1.185. The picture is an unedited capture of a real Bolt running this example on its sample data.

- Example: [`security-posture`](../kit/examples/security-posture)
- Capability row: `widget.gauge` (0.1.182), `widget.cards` (0.1.181), `widget.tabs` (0.1.185), `pane.stack` (0.1.184)
- How to get this: Copy `kit/examples/security-posture`; the Posture tab is a `kind: stack` with a `kind: cards` child and a `kind: gauge` child (0.1.182).

### Tabs in the right pane

<img src="images/obs-overview-tabs.png" alt="The =obs overview: a list of views on the left, tabs Overview, Trend and Alerts above tiles with rings and sparklines on the right." width="720">

=obs with Overview, Trend and Alerts as tabs over one list. Tabs need Bolt 0.1.185 or newer. The picture is an unedited capture of a real Bolt on public demo data.

- Example: [`tabs-gallery`](../kit/examples/tabs-gallery)
- Capability row: `widget.tabs` (0.1.185)
- How to get this: Copy `kit/examples/tabs-gallery` for the tabs.

### A table with a filter and marks

<img src="images/obs-alerts-tab.png" alt="The =obs Alerts tab: a filter box above a table of firing alerts with a mark, the alert name and open minutes." width="720">

The =obs alerts as a table: a filter box, a mark per row and the open minutes. Public demo data.

- Example: [`widget-gallery`](../kit/examples/widget-gallery)
- Capability row: `widget.table` (0.1.181), `pane.table_bars_mark` (0.1.184)
- How to get this: Copy `kit/examples/widget-gallery` for a table with bars and marks.

### A trend with a limit line and event marks

<img src="images/obs-trend-tab.png" alt="The =obs Trend tab: a line chart of firing alerts with a dashed limit line and event marks along the top." width="720">

Firing alerts over recent runs: a line, a dashed limit and marks where the count went over it. Public demo data.

- Example: [`widget-gallery`](../kit/examples/widget-gallery)
- Capability row: `widget.chart` (0.1.181), `pane.chart_limit_marker` (0.1.184)
- How to get this: Copy `kit/examples/widget-gallery` for a chart with a limit line and markers.

### Four panes in one view

<img src="images/gym-benefit-pane.png" alt="The =gym right pane: a 94 percent ring marked WATCH 80 percent, four tiles (left this year 38 USD, approved 453 USD, pending 109, per month 62 USD), an area chart of claims against an even pace with a cap line and a Yoga event mark, then a claims table with bars and ok, warn and error marks." width="720">

A wellness benefit on one pane: a ring, four tiles, a trend chart against an even pace, then the claims list. The gauge pane and the area chart need Bolt 0.1.182 or newer, and the stack pane 0.1.184, so this example needs Bolt 0.1.184. The picture is drawn by Bolt's own pane renderer from this example's sample data, not a capture of a running Bolt.

- Example: [`gym`](../kit/examples/gym)
- Capability row: `pane.stack` (0.1.184), `widget.gauge` (0.1.182), `widget.cards` (0.1.181), `widget.chart` (0.1.181), `widget.table` (0.1.181)
- How to get this: Copy `kit/examples/gym`; the overview view uses `kind: stack` with `bind.children`, one child per pane, and `visual_from` so every tile picks its own visual.

### A tile row, then a chart per takeaway

<img src="images/exec-brief-panes.png" alt="The =exec-brief right pane: four tiles (revenue Dec 6.2 M, cash 21.9 M, customers 441, churn 1.4 percent), then a line chart of revenue against plan with Price and Launch marks, then a cash area chart with a floor line, then a customers line chart." width="720">

Four tiles, then one chart per takeaway: revenue against plan, cash against a floor, and customers. The stack pane needs Bolt 0.1.184 or newer and the area chart 0.1.182. The picture is drawn by Bolt's own pane renderer from this example's sample data, not a capture of a running Bolt.

- Example: [`exec-brief`](../kit/examples/exec-brief)
- Capability row: `pane.stack` (0.1.184), `widget.cards` (0.1.181), `widget.chart` (0.1.181)
- How to get this: Copy `kit/examples/exec-brief`; every chart carries a `label` that states the takeaway, and `marker` puts an event on the chart.

### A pipeline in one pane

<img src="images/sales-pipeline-pane.png" alt="The =sales-pipeline right pane: an area chart of open pipeline 5.5 M against commit 4.4 M with a quota x3 limit line and Webinar and Launch marks, four tiles (open pipeline 5.5 M, coverage 3.2 x, win rate 27 percent, sales cycle 46 d), a stage funnel table with bars, then a top ten deals table with bars, idle days and ok, warn and error flags." width="720">

Open pipeline against commit, the four numbers that matter, the stage funnel and the top ten deals. The stack pane needs Bolt 0.1.184 or newer and the area chart 0.1.182. The picture is drawn by Bolt's own pane renderer from this example's sample data, not a capture of a running Bolt.

- Example: [`sales-pipeline`](../kit/examples/sales-pipeline)
- Capability row: `pane.stack` (0.1.184), `widget.cards` (0.1.181), `widget.chart` (0.1.181), `widget.table` (0.1.181), `pane.table_bars_mark` (0.1.184)
- How to get this: Copy `kit/examples/sales-pipeline`; the funnel table uses column `bars` and `mark`, and the deals table sums the column.

## Interactive panes, drilling and forms

Drill-down lists, per-row detail panes, footer actions, live lookup sources, and typed input forms.

### Tiles with meters, trends and badges

<img src="images/acme-dash-overview.png" alt="Bolt launcher with the =acme-dash chip: a list of compliance areas on the left and a grid of tiles on the right, each with a big number, a progress meter and a badge such as ON TRACK." width="720">

Compliance posture as tiles: a number, a meter and a status badge for each.

- Example: [`acme-dash`](../kit/examples/acme-dash)
- Capability row: `pane.tiles` (0.1.181), `widget.cards` (0.1.181)
- How to get this: Copy `kit/examples/acme-dash`; the overview view uses `kind: cards` with `bind.layout: "tiles"`.

### Drill and Back

<table width="100%"><tr><td width="50%" valign="top"><img src="images/acme-dash-drill.png" alt="Launcher showing =acme-dash with the input &quot;controls C-017&quot;: a Back row, then rows of linked tasks, with a detail pane on the right." width="440"></td><td width="50%" valign="top"><img src="images/acme-dash-drill-and-back.gif" alt="Animation: the =acme-dash list, Enter drills into controls, a detail pane appears, then Back returns to the overview." width="440"></td></tr></table>

Press Enter on a row to drill in; the first row is always Back.

- Example: [`acme-dash`](../kit/examples/acme-dash)
- Capability row: `nav.drill` (0.1.181), `nav.back` (0.1.181)
- How to get this: Give the overview rows a `nav` and set `presentation.view_arg`; see `acme-dash/utilities/acme-dash.yaml`.

### Per-row detail pane with actions

<table width="100%"><tr><td width="50%" valign="top"><img src="images/pulse-feed-story-pane.png" alt="Launcher showing =pulse-feed: a ranked list of Hacker News stories and, for the selected story, a pane with source, author, age, score and two buttons, Open post and Copy quote." width="440"></td><td width="50%" valign="top"><img src="images/pulse-feed-story-pane-actions.gif" alt="Animation: moving down the story list while the pane on the right follows each story, then the Open post and Copy quote buttons." width="440"></td></tr></table>

Each story gets its own pane, with Open post and Copy quote.

- Example: [`pulse-feed`](../kit/examples/pulse-feed)
- Capability row: `pane.per_row` (0.1.181), `actions.footer` (0.1.181), `widget.entity_preview` (0.1.181)
- How to get this: Copy `kit/examples/pulse-feed`: an `entity_preview` pane plus a top-level `actions` list.

### Entity preview with a tile above

<table width="100%"><tr><td width="50%" valign="top"><img src="images/sky-watch-paris-pane.png" alt="Launcher showing =sky-watch with the word paris: a temperature tile (13.6 C, Paris, France) above source, time and wind, with Open source and Copy summary buttons." width="440"></td><td width="50%" valign="top"><img src="images/sky-watch-paris.gif" alt="Animation: typing paris after =sky-watch and the weather pane filling in." width="440"></td></tr></table>

Type a city and get a temperature tile with the facts below.

- Example: [`sky-watch`](../kit/examples/sky-watch)
- Capability row: `widget.entity_preview` (0.1.181), `pane.tiles` (0.1.181)
- How to get this: Copy `kit/examples/sky-watch`: `bind.tiles_above` inside an `entity_preview`.

### Several live sources in one list

<img src="images/sky-watch-overview.png" alt="Launcher showing =sky-watch: four rows (space station, next launch, earthquakes, weather) with a pane about the selected launch." width="720">

One word, four sources: the space station, launches, quakes and weather.

- Example: [`sky-watch`](../kit/examples/sky-watch)
- Capability row: `parallel.sources` (0.1.181), `api.keyless` (0.1.181)
- How to get this: Copy `kit/examples/sky-watch` (no key needed).

### Chart

<img src="images/expense-tracker-chart.png" alt="Launcher showing =expense-tracker chart: a list of days with amounts and a bar chart on the right with latest 21.8 and peak 188." width="720">

A bar chart of daily spending next to the numbers.

- Example: [`expense-tracker`](../kit/examples/expense-tracker)
- Capability row: `widget.chart` (0.1.181), `pane.chart_mixed` (0.1.181)
- How to get this: Copy `kit/examples/expense-tracker`, the `chart` view (`kind: chart`, type bar).

### Tiles with a sparkline and a sample label

<img src="images/expense-tracker-tiles.png" alt="Launcher showing =expense-tracker: three menu rows and tiles for money spent (544 USD with a line), expenses logged and the biggest expense." width="720">

Spent this month against the budget, labelled as sample data.

- Example: [`expense-tracker`](../kit/examples/expense-tracker)
- Capability row: `pane.tiles` (0.1.181), `sample.mode` (0.1.181)
- How to get this: Copy `kit/examples/expense-tracker`; sample data shows until a key is added.

### Detail pane with Before, After and What changed

<table width="100%"><tr><td width="50%" valign="top"><img src="images/pipeline-board-detail-pane.png" alt="Launcher showing =pipeline-board changes: Run 305 selected and a detail pane with Before, After and What changed." width="440"></td><td width="50%" valign="top"><img src="images/pipeline-board-overview.png" alt="Launcher showing =pipeline-board: three menu rows and tiles for runs, passed and failed, labelled as sample data." width="440"></td></tr></table>

A change shown as Before and After next to the run list.

- Example: [`pipeline-board`](../kit/examples/pipeline-board)
- Capability row: `widget.detail` (0.1.181)
- How to get this: Copy `kit/examples/pipeline-board`, the `changes` view.

### Row Open and Copy (a place in Maps)

<table width="100%"><tr><td width="50%" valign="top"><img src="images/places-list-detail-pane.png" alt="Launcher showing =places-list: five places and a pane for Lantern Park with kind, distance, coordinates and Open and Copy buttons." width="440"></td><td width="50%" valign="top"><img src="images/places-list-overview.png" alt="Launcher showing =places-list: one Nearby places row and a tile showing 3 of 5 places open now, labelled as sample data." width="440"></td></tr></table>

Each place opens in the browser map and copies as text.

- Example: [`places-list`](../kit/examples/places-list)
- Capability row: `actions.maps_link` (0.1.181), `actions.row` (0.1.181)
- How to get this: Copy `kit/examples/places-list`; the row carries `open_url`.

### Form app

<table width="100%"><tr><td width="50%" valign="top"><img src="images/unit-convert-form.png" alt="Launcher showing =unit-convert as a form: Amount 12500, From km, To mi, with Cancel and Convert buttons." width="440"></td><td width="50%" valign="top"><img src="images/unit-convert-form.gif" alt="Animation: filling the Amount, From and To fields and pressing Convert." width="440"></td></tr></table>

Fill Amount, From and To, press Convert.

- Example: [`unit-convert`](../kit/examples/unit-convert)
- Capability row: `inputs.form` (0.1.181)
- How to get this: Copy `kit/examples/unit-convert`; `inputs` plus `submit.label`.

### Form result and detail pane

<table width="100%"><tr><td width="50%" valign="top"><img src="images/unit-convert-result-detail.png" alt="Launcher after Convert: seven rows from 12500 km = 7767.14 mi to yards, with a pane showing Result, Formula, Reverse and Kind." width="440"></td><td width="50%" valign="top"><img src="images/unit-convert-result-row-copy.png" alt="The same result list with the feet row selected and its Copy button showing at the right of the row." width="440"></td></tr></table>

One row per unit; the pane shows result, formula and reverse.

- Example: [`unit-convert`](../kit/examples/unit-convert)
- Capability row: `widget.detail` (0.1.181)
- How to get this: Same example; `right_widget.kind: detail`.

## Install and authoring flow

End-to-end pack install review, first-run approval, and CLI authoring commands.

### Install flow

<table width="100%"><tr><td width="33%" valign="top"><img src="images/install-review-card.png" alt="Bolt dialog Install utility pack for Acme Dash, listing a HIGH RISK block and the pack files, with Cancel and Accept and install buttons." width="290"></td><td width="33%" valign="top"><img src="images/acme-dash-run-approval.png" alt="Bolt dialog Run Acme Dash, with the list of files and their hashes and the Review files and Accept and continue buttons." width="290"></td><td width="33%" valign="top"><img src="images/install-flow.gif" alt="Animation: the install review card, then the first-run approval dialog." width="290"></td></tr></table>

Review what the pack can do, accept, then approve the first run.

- Example: [`acme-dash`](../kit/examples/acme-dash)
- Capability row: `platform.reapprove` (0.1.181), `permissions.block` (0.1.181)
- How to get this: Drop the `.boltpack` on the launcher; see `kit/examples/QUICKSTART.md`.

### Terminal flow

<table width="100%"><tr><td width="50%" valign="top"><img src="images/terminal-new-check.png" alt="Terminal showing ./bolt-apps new script-template my-tool, then ./bolt-apps check my-tool passing ten cases." width="440"></td><td width="50%" valign="top"><img src="images/terminal-ship.png" alt="Terminal showing the ship output: the pack file name and the five install steps." width="440"></td></tr></table>

`new`, `check`, `ship`: from template to a pack you can install (the app is named my-tool).

- Example: [`script-template`](../kit/examples/script-template)
- Capability row: none
- How to get this: See `kit/examples/QUICKSTART.md`.

## Not shown yet

JSON tree, branch explorer, repo-radar chart and the around example with live data have no clean recording yet.
