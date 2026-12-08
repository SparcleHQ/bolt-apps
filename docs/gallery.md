# See it in action

_Generated from `docs/gallery.json` and `kit/examples/capabilities.json` by `scripts/build-gallery.mjs`: edit the JSON, not this file._

> See [Anatomy of a Bolt App](anatomy.md) for the call-out key, [Widgets Reference](widgets.md) for every widget kind and Bolt version, and the 76 second video on the site: [sparcle.app/docs/extend/rich-apps](https://sparcle.app/docs/extend/rich-apps).

Bolt screens for each example app. Most of the pictures are unedited captures of a real Bolt running the example on its own sample data; three are drawn by Bolt's own pane renderer from the same sample data, and each of those entries says so. Sample data is labelled in the pictures (SAMPLE chips or rows). Each entry names the example folder under `kit/examples/` and the row in [`kit/examples/capabilities.json`](../kit/examples/capabilities.json).

## Contents

1. [Live streaming and agent apps (0.1.186)](#live-streaming-and-agent-apps-01186) (2)
2. [Rich multi-tab dashboards (0.1.185)](#rich-multi-tab-dashboards-01185) (13)
3. [Interactive panes, drilling and forms](#interactive-panes-drilling-and-forms) (11)
4. [Install and authoring flow](#install-and-authoring-flow) (2)

## Live streaming and agent apps (0.1.186)

Declarative `runtime: live` apps streaming over WebSockets or SSE in Bolt `0.1.186` and newer (`min_bolt_version: "0.1.186"`).

### Live WebSocket dashboard

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/live-pulse-ws-stream.gif" alt="Preview animation: Bolt launcher running =live-pulse-ws, streaming live WebSocket service latency bars against an SLO line and a throughput area chart with a green Live badge." width="480"></td><td valign="top">Requires Bolt 0.1.186 or newer (<code>min_bolt_version: &quot;0.1.186&quot;</code>): an unedited capture of Bolt streaming live WebSocket telemetry from a local sample server into a stacked latency bar chart with an SLO limit line, a throughput area chart and a live table, with no scripts.<br><br><strong>Example:</strong> <a href="../kit/examples/live-pulse-ws"><code>live-pulse-ws</code></a><br><br><strong>Capability row:</strong> <code>pane.stack</code> (0.1.184), <code>widget.chart</code> (0.1.181), <code>widget.table</code> (0.1.181), <code>pane.chart_limit_marker</code> (0.1.184), <code>pane.table_bars_mark</code> (0.1.184)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/live-pulse-ws</code>; uses <code>runtime: live</code> with <code>transport: ws</code> and <code>kind: stack</code>.</td></tr>
</table>

### Live ACP and SSE agent chat with interactive widgets

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/hermes-live-chat-widgets.gif" alt="Preview animation: streaming replies from a local ACP WebSocket agent in Bolt chat, then launching Hermes SSE, clicking Run Latency Benchmark on the skills table, and streaming a live utilization gauge (the gauge needs Bolt 0.1.182 or newer) and token latency chart." width="480"></td><td valign="top">Requires Bolt 0.1.186 or newer (<code>min_bolt_version: &quot;0.1.186&quot;</code>): an unedited capture of Bolt streaming replies from a local ACP WebSocket agent and switching to /hermes-live over SSE, then clicking Run Latency Benchmark on the skills table to stream a live utilization gauge (needs Bolt 0.1.182 or newer) and token latency chart in chat.<br><br><strong>Example:</strong> <a href="../kit/examples/hermes-live"><code>hermes-live</code></a><br><br><strong>Capability row:</strong> <code>widget.gauge</code> (0.1.182), <code>widget.chart</code> (0.1.181), <code>widget.table</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/hermes-live</code> (SSE chat) or <code>kit/examples/acp-agent-live</code> (ACP WebSocket chat).</td></tr>
</table>

## Rich multi-tab dashboards (0.1.185)

Multi-tab and stacked dashboards combining KPI tiles, gauges (`0.1.182`+), heatmaps (`0.1.182`+), marked charts, and bar/tone tables.

### Tiles over a bin fill heat map

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/inventory-floor.png" alt="The inventory app, Floor tab: tabs Floor, Reorder 16 and Movement above six tiles (bin fill 70 percent, stock value 85 k, below reorder 16, average cover 21 days, fill rate 97.4 percent, dock to stock 6.2 hours) and a bin fill heat map by aisle and shelf, from Shelf 1 to Shelf 6 of Aisle 1 to Aisle 4, each cell in a blue step." width="480"><br><br><img src="images/inventory-tabs.gif" alt="Animation: the inventory app, Floor tab with its tiles and heat map, then the Reorder tab with the low stock table, then the Movement tab." width="480"></td><td valign="top">The inventory app, Floor tab: six tiles (bin fill, stock value, below reorder, average cover, fill rate, dock to stock) over a bin fill heat map by aisle and shelf, then the Reorder tab as a low stock table with bars and marks. The heat map needs Bolt 0.1.182 or newer, the tile visuals and the table bars 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/inventory"><code>inventory</code></a><br><br><strong>Capability row:</strong> <code>widget.heatmap</code> (0.1.182), <code>widget.cards</code> (0.1.181), <code>pane.tile_visuals</code> (0.1.184), <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/inventory</code>; the Floor tab is a <code>kind: stack</code> with a <code>kind: cards</code> child and a <code>kind: heatmap</code> child (0.1.182).</td></tr>
</table>

### A margin ring, a marked trend and the numbers

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/finance-pnl-trend.png" alt="The finance app, Trend tab: a 20.8 percent operating margin gauge (the gauge pane needs Bolt 0.1.182 or newer) and a line chart of operating margin by month with a plan line and the Price, Freeze and FX marks." width="480"><br><br><img src="images/finance-tabs.gif" alt="Animation: the finance app, Overview tab with its tiles, then the Trend tab with the margin ring and the marked line chart, then the Detail tab with the variance table." width="480"></td><td valign="top">The finance app, Trend tab: the operating margin as a gauge, then the margin by month as a line against a plan line with the Price, Freeze and FX marks, then the revenue run rate as an area chart. The animation walks the Overview tiles, this Trend tab and the Detail table. The gauge pane needs Bolt 0.1.182 or newer, the chart limit line and the marks 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/finance-pnl"><code>finance-pnl</code></a><br><br><strong>Capability row:</strong> <code>widget.gauge</code> (0.1.182), <code>widget.chart</code> (0.1.181), <code>pane.chart_limit_marker</code> (0.1.184), <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/finance-pnl</code>; the Trend tab is a <code>kind: stack</code> with a <code>kind: gauge</code> child (0.1.182) and two <code>kind: chart</code> children, one of them with <code>limit</code> and <code>marker</code>.</td></tr>
</table>

### A variance table with bars and marks

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/finance-pnl-detail.png" alt="The =finance-pnl Detail tab: a table of the twelve business units with the revenue of each as a bar, the variance against plan and a tone mark per row." width="480"></td><td valign="top">The finance app, Detail tab: the twelve business units with the revenue of each as a bar, the variance against plan and a tone mark per row. The table bars and the marks need Bolt 0.1.184 or newer and the tabs 0.1.185. The picture is an unedited capture of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/finance-pnl"><code>finance-pnl</code></a><br><br><strong>Capability row:</strong> <code>widget.table</code> (0.1.181), <code>pane.table_bars_mark</code> (0.1.184), <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/finance-pnl</code>; the Detail tab table gives one column <code>bars</code> and one column <code>mark</code>.</td></tr>
</table>

### A queue table with bars and marks, then an SLA ring

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/support-desk-volume.png" alt="The support desk app, Queue tab: tiles for the team rating and the oldest open ticket, a filter box, then a table of the open tickets with the age of each as a bar and a tone mark for the SLA state." width="480"><br><br><img src="images/support-desk-sla.png" alt="The support desk app, SLA tab: a 91 percent SLA gauge (the gauge pane needs Bolt 0.1.182 or newer) over a bar chart of SLA met per day against a 95 percent target line, with the days it slipped marked." width="480"></td><td valign="top">The support desk app, Queue tab: the team rating and the oldest open ticket as tiles, a filter box, then the open tickets with the age of each as a bar and a tone mark for the SLA state. The SLA tab then shows the week at 91 percent as a gauge with the 85 percent floor under it, then SLA met per day as bars against a 95 percent target line with the days it slipped marked. The gauge pane needs Bolt 0.1.182 or newer, the chart limit line and the marks 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/support-desk"><code>support-desk</code></a><br><br><strong>Capability row:</strong> <code>widget.gauge</code> (0.1.182), <code>widget.chart</code> (0.1.181), <code>pane.chart_limit_marker</code> (0.1.184), <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/support-desk</code>; the SLA tab is a <code>kind: stack</code> with a <code>kind: gauge</code> child (0.1.182) and a bar <code>kind: chart</code> with <code>limit</code> and <code>marker</code>.</td></tr>
</table>

### Tiles, a spend chart and tables

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/marketing-campaigns-overview.png" alt="The =marketing-campaigns Overview tab: tabs Overview, Campaigns, Creatives and Watch above six tiles (spend 555 k, ROI 194 percent, conversions 19808, budget used 72 percent, click rate 2.9 percent, cost per sale 28 USD) and a donut chart of spend by channel (the donut chart needs Bolt 0.1.182 or newer)." width="480"></td><td valign="top">The marketing campaigns app, Overview tab: spend, ROI, conversions, budget used, click rate and cost per sale as tiles, then spend by channel as a donut chart, then weekly spend as a line against the weekly average with the events marked. The donut chart needs Bolt 0.1.182 or newer and the tabs 0.1.185. The picture is an unedited capture of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/marketing-campaigns"><code>marketing-campaigns</code></a><br><br><strong>Capability row:</strong> <code>widget.cards</code> (0.1.181), <code>widget.chart_182</code> (0.1.182), <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/marketing-campaigns</code>; the Overview tab is a <code>kind: stack</code> with a <code>kind: cards</code> child and two <code>kind: chart</code> children, one of them with <code>type: donut</code> (0.1.182).</td></tr>
</table>

### A savings ring, a spend chart and a teams table

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/cloud-cost-overview.png" alt="The cloud cost app, Overview tab: tiles for the anomalies and the cost per order, a 71 percent savings plan coverage gauge (the gauge pane needs Bolt 0.1.182 or newer) over the 60 percent floor, then an area chart of the monthly spend by service with a limit line and the SageMaker launch and savings plan budget marks." width="480"><br><br><img src="images/cloud-cost-teams.png" alt="The cloud cost app, Teams tab: tiles for the teams that spend the money and a table of the spend of each as a bar, the share of the budget used and a tone mark per team." width="480"></td><td valign="top">The cloud cost app, Overview tab: the anomalies and the cost per order as tiles, the savings plan coverage as a gauge at 71 percent over the 60 percent floor, then the monthly spend by service as an area chart with the limit line and the SageMaker launch and savings plan budget marks. The Teams tab then shows the teams that spend the money, with the spend of each as a bar and a tone mark for the ones over budget. The gauge pane needs Bolt 0.1.182 or newer, the chart limit line and the marks 0.1.184, and the tabs 0.1.185. The pictures are unedited captures of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/cloud-cost"><code>cloud-cost</code></a><br><br><strong>Capability row:</strong> <code>widget.table</code> (0.1.181), <code>pane.table_bars_mark</code> (0.1.184), <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/cloud-cost</code>; the Teams tab table gives one column <code>bars</code> and one column <code>mark</code>.</td></tr>
</table>

### A fix time ring with a target

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/security-posture.png" alt="The =security-posture Posture tab: tabs Posture, Findings 24 and Trend above six tiles (open findings 30, critical open 2, past SLA 4, fixed this week 11, fixed within SLA 87 percent, scan coverage 94 percent) and a 20 day median days to fix gauge (the gauge pane needs Bolt 0.1.182 or newer) against a 14 day target." width="480"></td><td valign="top">The security posture app, Posture tab: open findings, critical open, past SLA, fixed this week, fixed within SLA and scan coverage as six tiles, then the median days to fix as a gauge at 20 days against the 14 day target. The gauge pane needs Bolt 0.1.182 or newer and the tabs 0.1.185. The picture is an unedited capture of a real Bolt running this example on its sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/security-posture"><code>security-posture</code></a><br><br><strong>Capability row:</strong> <code>widget.gauge</code> (0.1.182), <code>widget.cards</code> (0.1.181), <code>widget.tabs</code> (0.1.185), <code>pane.stack</code> (0.1.184)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/security-posture</code>; the Posture tab is a <code>kind: stack</code> with a <code>kind: cards</code> child and a <code>kind: gauge</code> child (0.1.182).</td></tr>
</table>

### Tabs in the right pane

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/obs-overview-tabs.png" alt="The =obs overview: a list of views on the left, tabs Overview, Trend and Alerts above tiles with rings and sparklines on the right." width="480"></td><td valign="top">=obs with Overview, Trend and Alerts as tabs over one list. Tabs need Bolt 0.1.185 or newer. The picture is an unedited capture of a real Bolt on public demo data.<br><br><strong>Example:</strong> <a href="../kit/examples/tabs-gallery"><code>tabs-gallery</code></a><br><br><strong>Capability row:</strong> <code>widget.tabs</code> (0.1.185)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/tabs-gallery</code> for the tabs.</td></tr>
</table>

### A table with a filter and marks

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/obs-alerts-tab.png" alt="The =obs Alerts tab: a filter box above a table of firing alerts with a mark, the alert name and open minutes." width="480"></td><td valign="top">The =obs alerts as a table: a filter box, a mark per row and the open minutes. Public demo data.<br><br><strong>Example:</strong> <a href="../kit/examples/widget-gallery"><code>widget-gallery</code></a><br><br><strong>Capability row:</strong> <code>widget.table</code> (0.1.181), <code>pane.table_bars_mark</code> (0.1.184)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/widget-gallery</code> for a table with bars and marks.</td></tr>
</table>

### A trend with a limit line and event marks

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/obs-trend-tab.png" alt="The =obs Trend tab: a line chart of firing alerts with a dashed limit line and event marks along the top." width="480"></td><td valign="top">Firing alerts over recent runs: a line, a dashed limit and marks where the count went over it. Public demo data.<br><br><strong>Example:</strong> <a href="../kit/examples/widget-gallery"><code>widget-gallery</code></a><br><br><strong>Capability row:</strong> <code>widget.chart</code> (0.1.181), <code>pane.chart_limit_marker</code> (0.1.184)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/widget-gallery</code> for a chart with a limit line and markers.</td></tr>
</table>

### Four panes in one view

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/gym-benefit-pane.png" alt="The =gym right pane: a 94 percent ring marked WATCH 80 percent, four tiles (left this year 38 USD, approved 453 USD, pending 109, per month 62 USD), an area chart of claims against an even pace with a cap line and a Yoga event mark, then a claims table with bars and ok, warn and error marks." width="480"></td><td valign="top">A wellness benefit on one pane: a ring, four tiles, a trend chart against an even pace, then the claims list. The gauge pane and the area chart need Bolt 0.1.182 or newer, and the stack pane 0.1.184, so this example needs Bolt 0.1.184. The picture is drawn by Bolt's own pane renderer from this example's sample data, not a capture of a running Bolt.<br><br><strong>Example:</strong> <a href="../kit/examples/gym"><code>gym</code></a><br><br><strong>Capability row:</strong> <code>pane.stack</code> (0.1.184), <code>widget.gauge</code> (0.1.182), <code>widget.cards</code> (0.1.181), <code>widget.chart</code> (0.1.181), <code>widget.table</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/gym</code>; the overview view uses <code>kind: stack</code> with <code>bind.children</code>, one child per pane, and <code>visual_from</code> so every tile picks its own visual.</td></tr>
</table>

### A tile row, then a chart per takeaway

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/exec-brief-panes.png" alt="The =exec-brief right pane: four tiles (revenue Dec 6.2 M, cash 21.9 M, customers 441, churn 1.4 percent), then a line chart of revenue against plan with Price and Launch marks, then a cash area chart with a floor line, then a customers line chart." width="480"></td><td valign="top">Four tiles, then one chart per takeaway: revenue against plan, cash against a floor, and customers. The stack pane needs Bolt 0.1.184 or newer and the area chart 0.1.182. The picture is drawn by Bolt's own pane renderer from this example's sample data, not a capture of a running Bolt.<br><br><strong>Example:</strong> <a href="../kit/examples/exec-brief"><code>exec-brief</code></a><br><br><strong>Capability row:</strong> <code>pane.stack</code> (0.1.184), <code>widget.cards</code> (0.1.181), <code>widget.chart</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/exec-brief</code>; every chart carries a <code>label</code> that states the takeaway, and <code>marker</code> puts an event on the chart.</td></tr>
</table>

### A pipeline in one pane

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/sales-pipeline-pane.png" alt="The =sales-pipeline right pane: an area chart of open pipeline 5.5 M against commit 4.4 M with a quota x3 limit line and Webinar and Launch marks, four tiles (open pipeline 5.5 M, coverage 3.2 x, win rate 27 percent, sales cycle 46 d), a stage funnel table with bars, then a top ten deals table with bars, idle days and ok, warn and error flags." width="480"></td><td valign="top">Open pipeline against commit, the four numbers that matter, the stage funnel and the top ten deals. The stack pane needs Bolt 0.1.184 or newer and the area chart 0.1.182. The picture is drawn by Bolt's own pane renderer from this example's sample data, not a capture of a running Bolt.<br><br><strong>Example:</strong> <a href="../kit/examples/sales-pipeline"><code>sales-pipeline</code></a><br><br><strong>Capability row:</strong> <code>pane.stack</code> (0.1.184), <code>widget.cards</code> (0.1.181), <code>widget.chart</code> (0.1.181), <code>widget.table</code> (0.1.181), <code>pane.table_bars_mark</code> (0.1.184)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/sales-pipeline</code>; the funnel table uses column <code>bars</code> and <code>mark</code>, and the deals table sums the column.</td></tr>
</table>

## Interactive panes, drilling and forms

Drill-down lists, per-row detail panes, footer actions, live lookup sources, and typed input forms.

### Tiles with meters, trends and badges

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/acme-dash-overview.png" alt="Bolt launcher with the =acme-dash chip: a list of compliance areas on the left and a grid of tiles on the right, each with a big number, a progress meter and a badge such as ON TRACK." width="480"></td><td valign="top">Compliance posture as tiles: a number, a meter and a status badge for each.<br><br><strong>Example:</strong> <a href="../kit/examples/acme-dash"><code>acme-dash</code></a><br><br><strong>Capability row:</strong> <code>pane.tiles</code> (0.1.181), <code>widget.cards</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/acme-dash</code>; the overview view uses <code>kind: cards</code> with <code>bind.layout: &quot;tiles&quot;</code>.</td></tr>
</table>

### Drill and Back

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/acme-dash-drill.png" alt="Launcher showing =acme-dash with the input &quot;controls C-017&quot;: a Back row, then rows of linked tasks, with a detail pane on the right." width="480"><br><br><img src="images/acme-dash-drill-and-back.gif" alt="Animation: the =acme-dash list, Enter drills into controls, a detail pane appears, then Back returns to the overview." width="480"></td><td valign="top">Press Enter on a row to drill in; the first row is always Back.<br><br><strong>Example:</strong> <a href="../kit/examples/acme-dash"><code>acme-dash</code></a><br><br><strong>Capability row:</strong> <code>nav.drill</code> (0.1.181), <code>nav.back</code> (0.1.181)<br><br><strong>How to get this:</strong> Give the overview rows a <code>nav</code> and set <code>presentation.view_arg</code>; see <code>acme-dash/utilities/acme-dash.yaml</code>.</td></tr>
</table>

### Per-row detail pane with actions

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/pulse-feed-story-pane.png" alt="Launcher showing =pulse-feed: a ranked list of Hacker News stories and, for the selected story, a pane with source, author, age, score and two buttons, Open post and Copy quote." width="480"><br><br><img src="images/pulse-feed-story-pane-actions.gif" alt="Animation: moving down the story list while the pane on the right follows each story, then the Open post and Copy quote buttons." width="480"></td><td valign="top">Each story gets its own pane, with Open post and Copy quote.<br><br><strong>Example:</strong> <a href="../kit/examples/pulse-feed"><code>pulse-feed</code></a><br><br><strong>Capability row:</strong> <code>pane.per_row</code> (0.1.181), <code>actions.footer</code> (0.1.181), <code>widget.entity_preview</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/pulse-feed</code>: an <code>entity_preview</code> pane plus a top-level <code>actions</code> list.</td></tr>
</table>

### Entity preview with a tile above

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/sky-watch-paris-pane.png" alt="Launcher showing =sky-watch with the word paris: a temperature tile (13.6 C, Paris, France) above source, time and wind, with Open source and Copy summary buttons." width="480"><br><br><img src="images/sky-watch-paris.gif" alt="Animation: typing paris after =sky-watch and the weather pane filling in." width="480"></td><td valign="top">Type a city and get a temperature tile with the facts below.<br><br><strong>Example:</strong> <a href="../kit/examples/sky-watch"><code>sky-watch</code></a><br><br><strong>Capability row:</strong> <code>widget.entity_preview</code> (0.1.181), <code>pane.tiles</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/sky-watch</code>: <code>bind.tiles_above</code> inside an <code>entity_preview</code>.</td></tr>
</table>

### Several live sources in one list

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/sky-watch-overview.png" alt="Launcher showing =sky-watch: four rows (space station, next launch, earthquakes, weather) with a pane about the selected launch." width="480"></td><td valign="top">One word, four sources: the space station, launches, quakes and weather.<br><br><strong>Example:</strong> <a href="../kit/examples/sky-watch"><code>sky-watch</code></a><br><br><strong>Capability row:</strong> <code>parallel.sources</code> (0.1.181), <code>api.keyless</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/sky-watch</code> (no key needed).</td></tr>
</table>

### Chart

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/expense-tracker-chart.png" alt="Launcher showing =expense-tracker chart: a list of days with amounts and a bar chart on the right with latest 21.8 and peak 188." width="480"></td><td valign="top">A bar chart of daily spending next to the numbers.<br><br><strong>Example:</strong> <a href="../kit/examples/expense-tracker"><code>expense-tracker</code></a><br><br><strong>Capability row:</strong> <code>widget.chart</code> (0.1.181), <code>pane.chart_mixed</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/expense-tracker</code>, the <code>chart</code> view (<code>kind: chart</code>, type bar).</td></tr>
</table>

### Tiles with a sparkline and a sample label

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/expense-tracker-tiles.png" alt="Launcher showing =expense-tracker: three menu rows and tiles for money spent (544 USD with a line), expenses logged and the biggest expense." width="480"></td><td valign="top">Spent this month against the budget, labelled as sample data.<br><br><strong>Example:</strong> <a href="../kit/examples/expense-tracker"><code>expense-tracker</code></a><br><br><strong>Capability row:</strong> <code>pane.tiles</code> (0.1.181), <code>sample.mode</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/expense-tracker</code>; sample data shows until a key is added.</td></tr>
</table>

### Detail pane with Before, After and What changed

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/pipeline-board-detail-pane.png" alt="Launcher showing =pipeline-board changes: Run 305 selected and a detail pane with Before, After and What changed." width="480"><br><br><img src="images/pipeline-board-overview.png" alt="Launcher showing =pipeline-board: three menu rows and tiles for runs, passed and failed, labelled as sample data." width="480"></td><td valign="top">A change shown as Before and After next to the run list.<br><br><strong>Example:</strong> <a href="../kit/examples/pipeline-board"><code>pipeline-board</code></a><br><br><strong>Capability row:</strong> <code>widget.detail</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/pipeline-board</code>, the <code>changes</code> view.</td></tr>
</table>

### Row Open and Copy (a place in Maps)

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/places-list-detail-pane.png" alt="Launcher showing =places-list: five places and a pane for Lantern Park with kind, distance, coordinates and Open and Copy buttons." width="480"><br><br><img src="images/places-list-overview.png" alt="Launcher showing =places-list: one Nearby places row and a tile showing 3 of 5 places open now, labelled as sample data." width="480"></td><td valign="top">Each place opens in the browser map and copies as text.<br><br><strong>Example:</strong> <a href="../kit/examples/places-list"><code>places-list</code></a><br><br><strong>Capability row:</strong> <code>actions.maps_link</code> (0.1.181), <code>actions.row</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/places-list</code>; the row carries <code>open_url</code>.</td></tr>
</table>

### Form app

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/unit-convert-form.png" alt="Launcher showing =unit-convert as a form: Amount 12500, From km, To mi, with Cancel and Convert buttons." width="480"><br><br><img src="images/unit-convert-form.gif" alt="Animation: filling the Amount, From and To fields and pressing Convert." width="480"></td><td valign="top">Fill Amount, From and To, press Convert.<br><br><strong>Example:</strong> <a href="../kit/examples/unit-convert"><code>unit-convert</code></a><br><br><strong>Capability row:</strong> <code>inputs.form</code> (0.1.181)<br><br><strong>How to get this:</strong> Copy <code>kit/examples/unit-convert</code>; <code>inputs</code> plus <code>submit.label</code>.</td></tr>
</table>

### Form result and detail pane

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/unit-convert-result-detail.png" alt="Launcher after Convert: seven rows from 12500 km = 7767.14 mi to yards, with a pane showing Result, Formula, Reverse and Kind." width="480"><br><br><img src="images/unit-convert-result-row-copy.png" alt="The same result list with the feet row selected and its Copy button showing at the right of the row." width="480"></td><td valign="top">One row per unit; the pane shows result, formula and reverse.<br><br><strong>Example:</strong> <a href="../kit/examples/unit-convert"><code>unit-convert</code></a><br><br><strong>Capability row:</strong> <code>widget.detail</code> (0.1.181)<br><br><strong>How to get this:</strong> Same example; <code>right_widget.kind: detail</code>.</td></tr>
</table>

## Install and authoring flow

End-to-end pack install review, first-run approval, and CLI authoring commands.

### Install flow

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/install-review-card.png" alt="Bolt dialog Install utility pack for Acme Dash, listing a HIGH RISK block and the pack files, with Cancel and Accept and install buttons." width="480"><br><br><img src="images/acme-dash-run-approval.png" alt="Bolt dialog Run Acme Dash, with the list of files and their hashes and the Review files and Accept and continue buttons." width="480"><br><br><img src="images/install-flow.gif" alt="Animation: the install review card, then the first-run approval dialog." width="480"></td><td valign="top">Review what the pack can do, accept, then approve the first run.<br><br><strong>Example:</strong> <a href="../kit/examples/acme-dash"><code>acme-dash</code></a><br><br><strong>Capability row:</strong> <code>platform.reapprove</code> (0.1.181), <code>permissions.block</code> (0.1.181)<br><br><strong>How to get this:</strong> Drop the <code>.boltpack</code> on the launcher; see <code>kit/examples/QUICKSTART.md</code>.</td></tr>
</table>

### Terminal flow

<table width="100%">
<tr><th width="480">Preview</th><th>Details</th></tr>
<tr><td width="480" valign="top"><img src="images/terminal-new-check.png" alt="Terminal showing ./bolt-apps new script-template my-tool, then ./bolt-apps check my-tool passing ten cases." width="480"><br><br><img src="images/terminal-ship.png" alt="Terminal showing the ship output: the pack file name and the five install steps." width="480"></td><td valign="top"><code>new</code>, <code>check</code>, <code>ship</code>: from template to a pack you can install (the app is named my-tool).<br><br><strong>Example:</strong> <a href="../kit/examples/script-template"><code>script-template</code></a><br><br><strong>Capability row:</strong> none<br><br><strong>How to get this:</strong> See <code>kit/examples/QUICKSTART.md</code>.</td></tr>
</table>

## Live workspace and public-API examples

These examples under `kit/examples/` connect to live local tools or free public APIs with built-in fixture fallbacks (screenshots will follow):

| Example | Title | Right pane | Live source |
|---|---|---|---|
| [`fzf-find`](../kit/examples/fzf-find) | FZF File Finder | `markdown` + `emits: File` (Enter opens, Tab reveals in Finder) | Local `fzf --filter` workspace scan |
| [`star-watch`](../kit/examples/star-watch) | Night Sky Watch | `entity_preview` + 440x220 PNG `hero` (0.1.182+) | Open-Meteo + Open-Meteo Geo + WhereTheISS |
| [`flight-watch`](../kit/examples/flight-watch) | Live Flight Watch | `entity_preview` + 440x220 PNG `hero` (0.1.182+) | OpenSky Network + AviationWeather.gov + Open-Meteo |
| [`diet-check`](../kit/examples/diet-check) | Diet & Nutrition Search | `entity_preview` | Open Food Facts |
| [`recipe-hunt`](../kit/examples/recipe-hunt) | Recipe Finder | `entity_preview` | TheMealDB |
| [`code-search`](../kit/examples/code-search) | OSS Code Search | `markdown` | `grep.app` + optional `GITHUB_TOKEN` |
| [`pkg-radar`](../kit/examples/pkg-radar) | Package Registry Radar | `markdown` | npm, PyPI, crates.io + OSV.dev |
| [`domain-intel`](../kit/examples/domain-intel) | Domain Recon | `detail` | Google DoH + RDAP + `crt.sh` |
| [`edgar-fx`](../kit/examples/edgar-fx) | EDGAR & FX Brief | `json_tree` | SEC EDGAR XBRL + Frankfurter ECB FX |
| [`med-lookup`](../kit/examples/med-lookup) | Med & Trials Lookup | `entity_preview` | openFDA + ClinicalTrials.gov |
| [`mdn-docs`](../kit/examples/mdn-docs) | MDN Web Docs | `entity_preview` | MDN Web Docs |
| [`hn-pulse`](../kit/examples/hn-pulse) | Hacker News Pulse | `entity_preview` | HN Algolia |
| [`oss-radar`](../kit/examples/oss-radar) | Open Source Radar | `entity_preview` | GitHub Search API |
| [`paper-radar`](../kit/examples/paper-radar) | Paper Radar | `entity_preview` | OpenAlex API |
| [`reddit-pulse`](../kit/examples/reddit-pulse) | Community Threads | `markdown` | Lemmy API + optional `REDDIT_ACCESS_TOKEN` |
| [`social-pulse`](../kit/examples/social-pulse) | Social Pulse | `markdown` | Bluesky API + optional `X_BEARER_TOKEN` |
| [`account-intel`](../kit/examples/account-intel) | Account Intel | `entity_preview` | Google DoH + RDAP + HN Algolia |
| [`talent-pulse`](../kit/examples/talent-pulse) | Talent & Author Pulse | `entity_preview` | GitHub Users + OpenAlex Authors |
| [`geo-weather`](../kit/examples/geo-weather) | City Weather & Air Quality | `markdown` | Open-Meteo Forecast + Air Quality |
| [`cloud-status`](../kit/examples/cloud-status) | Cloud Status Board | `tabs` (0.1.185+) + `graph` (0.1.184+) | 7 public Statuspage feeds |

## Not shown yet

JSON tree, branch explorer, repo-radar chart, the around example, and the 20 live workspace/public-API examples above have no clean Bolt capture yet.
