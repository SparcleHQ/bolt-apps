# Bolt Apps: what works today and what is coming

Last updated 2026-11-29. This page says what you can build with Bolt Apps now, and what we are working on. We do not give dates. If a thing is under "coming", it is not available yet.

## What works today

Each row below is covered by this repository's tests; check the version note on each row. Bolt 0.1.185 enforces `min_bolt_version` on `.boltpack` install; set `min_bolt_version` to match the newest feature your app uses (the checker tells you).

| You want | What you write | Notes |
|---|---|---|
| Numbers that stand out | `cards` with `layout: tiles`: a value, a unit, a trend line, a target, a limit | Rings, meters and bullet bars |
| Text in a tile | `cards` with `layout: tiles`: short words up to 24 characters | Clean text tile without a meter or unit (`0.1.185`) |
| A table you can scan | `table` with columns, number formats, bars, tone marks and totals | Sorting and filtering are built in |
| A trend | `chart` with a line or area, a limit line, and marks for events | A deploy or an alert shows as a marker |
| Several views in one pane | `tabs` with a count and a status shape per tab | Needs `min_bolt_version` 0.1.185 |
| Rich detail panes | `stack` or `tabs` with `mode: selected_row` and `where: {{row.field}}` | Holds tiles, charts, gauges and tables for the selected row (`0.1.185`) |
| A heatmap or a gauge | `heatmap`, `gauge` | Needs Bolt 182 or newer. See [`kit/examples/CAPABILITIES.md`](../kit/examples/CAPABILITIES.md) |
| A service map | `graph` | Draws nodes, status shapes and links (`0.1.184`) |
| Several widgets in one view | `stack` | Tiles, a chart and a table together (`0.1.184`) |
| A check before you ship | `bolt-apps lint`, `check`, `pack` | The checker works out the safety tier and refuses a lower claim |
| A plain-words sheet at install | Bolt lists what a pack can do before it runs | You confirm it |

See [Anatomy of a Bolt App](anatomy.md) for which key draws what, and the [gallery](gallery.md) for the screens.

## What we are working on (not available yet)

| Idea | What it would let you do | State |
|---|---|---|
| Draw any d3 widget | Write d3 drawing code that Bolt would run isolated from the network, files and accounts. Bolt would supply the data, size, theme, keyboard handling and tooltips. Treemaps, sankeys, maps and your own layouts would use one contract. | Design stage. We have not proven the sandbox on every platform. |
| Colour that means something | Green, amber and red on tile values, rings and list rows, taken from Bolt's theme | Planned |
| Chart extensions | Stacked bars and areas, a forecast band, scatter and bubble | Planned |
| Better loading | Show the last results at once with "updated 2 min ago, refreshing" | Planned |
| Forms next to a chart | An input form inside the right pane | Under discussion |
| Live data (`runtime: live`) | Declarative `http`, `sse`, `ws`, and `acp` streams for dashboards and chat agents (`live-pulse-ws`, `live-metrics-http`, `hermes-live`, `acp-agent-live`). See [live-apps-and-agents.md](live-apps-and-agents.md) and [`demo-servers/README.md`](../demo-servers/README.md). | **Preview in Bolt 0.1.186** (dev builds, not in a public release yet) |

Pictures of the new widgets will appear here once they exist in Bolt itself. We will not show hand-drawn pictures as if they were Bolt.

## d3 plot prototypes (design stage, not in Bolt yet)

These are **not** Bolt screens and are **not** shipping in Bolt 0.1.186. These six pictures are prototypes: real d3 code drawn by a prototype of a plot widget in a test browser, with Bolt's colours and invented sample data. A Bolt App cannot draw them today, and no Bolt release has them yet. The idea: you write a small d3 script, hand Bolt your data, and Bolt draws it in the pane with its own keyboard handling, theme and tooltips, so a layout built from the d3 modules Bolt bundles could work without a new Bolt widget for each one. We have not yet proven that the drawing stays contained and responsive in Bolt on macOS and Windows. We give no dates.

<table width="100%">
<tr><th width="440">Prototype preview</th><th>Concept and sample data</th></tr>
<tr>
<td width="440" valign="top"><img src="images/prototype-stacked-area.png" alt="Prototype: a stacked area chart of monthly spend by service over twelve months, drawn with d3 on sample data." width="440"></td>
<td valign="top"><strong>Stacked area chart (prototype)</strong><br><br>Monthly spend by service over twelve months, drawn with d3 on sample data in a test browser. Not shipped in Bolt yet.</td>
</tr>
<tr>
<td width="440" valign="top"><img src="images/prototype-treemap.png" alt="Prototype: a treemap of spend by service, drawn with d3 on sample data." width="440"></td>
<td valign="top"><strong>Treemap (prototype)</strong><br><br>Spend breakdown by service as a proportional treemap, drawn with d3 on sample data. Not shipped in Bolt yet.</td>
</tr>
<tr>
<td width="440" valign="top"><img src="images/prototype-sankey.png" alt="Prototype: a sankey diagram of sales deals flowing from lead source through stages to won or lost, drawn with d3 on sample data." width="440"></td>
<td valign="top"><strong>Sankey flow (prototype)</strong><br><br>Sales deal flow from lead source through pipeline stages to won or lost, drawn with d3 on sample data. Not shipped in Bolt yet.</td>
</tr>
<tr>
<td width="440" valign="top"><img src="images/prototype-world-map.png" alt="Prototype: a world map coloured by sales per country, drawn with d3 on sample data." width="440"></td>
<td valign="top"><strong>Choropleth world map (prototype)</strong><br><br>World map coloured by sales volume per country, drawn with d3 on sample data. Not shipped in Bolt yet.</td>
</tr>
<tr>
<td width="440" valign="top"><img src="images/prototype-route-arcs.png" alt="Prototype: a map of the United States with invented shipping routes between hub cities, drawn with d3 on sample data." width="440"></td>
<td valign="top"><strong>Route arc map (prototype)</strong><br><br>Map of shipping routes connecting hub cities, drawn with d3 on sample data. Not shipped in Bolt yet.</td>
</tr>
<tr>
<td width="440" valign="top"><img src="images/prototype-waterfall.png" alt="Prototype: a waterfall chart from revenue down to net income, drawn with d3 on sample data." width="440"></td>
<td valign="top"><strong>Waterfall chart (prototype)</strong><br><br>Bridge chart walking from gross revenue down to net income, drawn with d3 on sample data. Not shipped in Bolt yet.</td>
</tr>
</table>

## How we check ourselves

We build sample apps and render them through the real Bolt widgets. When a sample shows something Bolt cannot draw, we write the gap down and fix it.

## Try it

Pack an app with `bolt-apps pack`, then drop the `.boltpack` file on the Bolt launcher or into chat. Bolt shows what the pack can do before you confirm.
