# Third-party notices

This repository contains no third-party source code. The toolkit has no dependencies and the
Python kit uses only the Python standard library.

Some example apps, when you run them in Bolt on your own device, ask free public web services
for data and show it to you. Those services, their data and their words are not ours and are
not covered by the Apache License. Each belongs to its provider and is used under the
provider's own terms, linked below. Nothing here is legal advice. Each row was checked
against the provider's own page on 2026-11-17; where a page did not state a licence, this
file says so instead of guessing.

The toolkit does not fetch or store any of this data. An example's script may cache answers
for a while under `~/.bolt-apps/cache/<app id>/` on your computer (see [PRIVACY.md](PRIVACY.md)).
The fixture files in the examples are invented sample data and are ours, under the Apache
License.

## Services the examples contact

| Service and host | Used by | What the provider says | Credit to show | Terms |
|---|---|---|---|---|
| OpenStreetMap data through Nominatim (`nominatim.openstreetmap.org`) and Overpass (`overpass-api.de`); links to `www.openstreetmap.org` | around (data); places-list, sky-watch, lookup-template (map links only) | Data is open under the Open Database Licence (ODbL) by the OpenStreetMap Foundation; credit OpenStreetMap and its contributors and make clear the data is under the ODbL. Nominatim: at most 1 request a second, a User-Agent that names the app, show attribution. Overpass public server: under about 10,000 queries and 1 GB a day. | Map data (c) OpenStreetMap contributors, ODbL | <https://www.openstreetmap.org/copyright>, <https://operations.osmfoundation.org/policies/nominatim/>, <https://wiki.openstreetmap.org/wiki/Overpass_API> |
| Open-Meteo (`api.open-meteo.com`, `geocoding-api.open-meteo.com`, `air-quality-api.open-meteo.com`) | around, sky-watch, lookup-template, geo-weather, star-watch, flight-watch | The free API is for non-commercial use only ("You may only use the free API services for non-commercial purposes"), under 10,000 calls a day, and you accept the CC BY 4.0 licence. These examples are demos: for commercial use get an Open-Meteo commercial plan and API key. | Weather data by Open-Meteo.com (CC BY 4.0) | <https://open-meteo.com/en/terms>, <https://open-meteo.com/en/licence> |
| Wikipedia (`en.wikipedia.org`) | around | Text is licensed by its contributors under CC BY-SA 4.0 (and GFDL); reuse needs credit and the same licence. | Landmarks from Wikipedia (CC BY-SA) | <https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use> (section 7) |
| CityBikes (`api.citybik.es`) | around | A free service. Its one condition: an app that uses the API should say so and link the project page. It says its data is "not exactly open data". No licence is stated. | Bikes by CityBikes, linking <https://citybik.es/> (the around example now shows the link) | <https://api.citybik.es/v2/> (section "Terms of Service") |
| USGS earthquake feed (`earthquake.usgs.gov`) | sky-watch | USGS says most of its website content is in the U.S. public domain, but not everything on its sites; non-USGS material may be copyrighted. It does not say which terms apply to this feed specifically. | Earthquake data from the U.S. Geological Survey | <https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits> |
| Launch Library 2 (`ll.thespacedevs.com`) | sky-watch | Free for up to 15 unauthenticated requests an hour. No data licence found on the page we read. | Launch data from The Space Devs (Launch Library 2) | <https://thespacedevs.com/llapi> |
| Where the ISS at? (`api.wheretheiss.at`) | sky-watch, star-watch | No authentication, limited to roughly 1 request a second. No data licence found on the page we read. | ISS position from wheretheiss.at | <https://wheretheiss.at/w/developer> |
| Hacker News API (`hacker-news.firebaseio.com`) | pulse-feed, feed-template | Public data in near real time; the API page states no rate limit and no data licence. Stories and comments are posts by their authors. | Hacker News | <https://github.com/HackerNews/API>, <https://www.ycombinator.com/legal/> |
| Hacker News search by Algolia (`hn.algolia.com`) | pulse-feed, repo-radar, hn-pulse, account-intel | We could not read a licence statement on the provider's page. See the provider's terms. | Hacker News search by Algolia | <https://hn.algolia.com/api> |
| GitHub REST API (`api.github.com`) | repo-radar, oss-radar, code-search, talent-pulse | GitHub's API terms: abuse or excessive requests may suspend API access; do not share tokens to exceed rate limits. | GitHub | <https://docs.github.com/en/site-policy/github-terms/github-terms-of-service> (section H) |
| npm registry and download counts (`registry.npmjs.org`, `api.npmjs.org`) | repo-radar, pkg-radar | Download-count queries are limited to 18 months of data. We found no data licence statement. See the provider's terms. | npm | <https://github.com/npm/registry/blob/main/docs/download-counts.md> |
| OSV (`api.osv.dev`) | repo-radar, pkg-radar | The OSV data page lists the licence of each source database (for example CC BY 4.0 for GitHub, PyPI and Go advisories, CC0 for the Rust advisory database); the licence depends on the entry's source. | Vulnerability data from OSV.dev and its listed sources | <https://google.github.io/osv.dev/data/> |
| Coroot HTTP API (`demo.coroot.com` by default, or the address you set) | coroot | Coroot is Apache-2.0 (<https://github.com/coroot/coroot>). The demo is Coroot's hosted instance, read anonymously; we found no data licence or rate limit on it. The API is the one Coroot's own UI uses and is not a versioned public API. See the provider's terms. | Coroot | <https://docs.coroot.com> |
| Prometheus HTTP API (`demo.promlabs.com` by default, or the address you set) | obs | Prometheus is Apache-2.0 (<https://github.com/prometheus/prometheus>). The demo is PromLabs' hosted instance, read anonymously; we found no data licence or rate limit on it. See the provider's terms. | Prometheus | <https://prometheus.io/docs/prometheus/latest/querying/api/> |
| AWS CLI (`aws cloudwatch describe-alarms`, run on your computer) | obs | Run by you with your own AWS sign-in; no data leaves your computer except what the AWS CLI sends to AWS. The AWS CLI is Apache-2.0. See AWS's terms. | AWS | <https://docs.aws.amazon.com/cli/latest/reference/cloudwatch/describe-alarms.html> |
| VictoriaMetrics playground (`play.victoriametrics.com`) | obs | VictoriaMetrics is Apache-2.0. A public playground read anonymously through its Prometheus-compatible API; we found no data licence or rate limit on it. See the provider's terms. | VictoriaMetrics | <https://docs.victoriametrics.com/> |
| Grafana play (`play.grafana.org`) | obs | Grafana is AGPL-3.0; obs only reads its HTTP API. A public demo read anonymously for alert rules; we found no data licence or rate limit on it. See the provider's terms. | Grafana Labs | <https://grafana.com/docs/grafana/latest/developers/http_api/> |
| Netdata public demo (`london.my-netdata.io`) | obs | Netdata is GPL-3.0; obs only reads its HTTP API. A public demo agent read anonymously for active alarms; we found no data licence or rate limit on it. See the provider's terms. | Netdata | <https://learn.netdata.cloud/docs/developer-and-contributor-corner/rest-api/queries> |
| Status pages (`githubstatus.com`, `cloudflarestatus.com`, `status.openai.com`, `status.datadoghq.com`, `www.vercel-status.com`, `linearstatus.com`, `status.atlassian.com`) | obs, cloud-status | Public vendor status pages served by Atlassian Statuspage or a compatible format; component and incident status read without a key. We found no data licence stated. See each vendor's terms. | Each status page provider | <https://developer.statuspage.io/> |
| Art Institute of Chicago (`api.artic.edu`, `www.artic.edu`) | script-template | Data from the public API and images marked "CC0 Public Domain Designation" are CC0. Other text, images and site content may be protected; the API docs warn that some images are not public domain and the user must check. The example asks for public domain works only. | The Art Institute of Chicago | <https://www.artic.edu/terms>, <https://www.artic.edu/image-licensing>, <https://api.artic.edu/docs/> |
| NASA Astronomy Picture of the Day (`api.nasa.gov`) | around (a free key is required, never `DEMO_KEY`); feed-template (template setting, off until you add a key) | NASA says its content generally is not subject to copyright in the United States and may be used without permission in a factual way that does not imply endorsement; NASA should be acknowledged as the source. The APOD page says some of its images are credited to other owners and are copyrighted, and neither NASA nor APOD can grant permission for those. Check the provider terms for the key itself. | Astronomy Picture of the Day, NASA, and the credit line the response gives for each picture | <https://www.nasa.gov/nasa-brand-center/images-and-media/>, <https://apod.nasa.gov/apod/lib/about_apod.html>, <https://api.nasa.gov/> |
| NVIDIA NIM (`integrate.api.nvidia.com`) | nemoclaw-nim | Example connects to NVIDIA's hosted NIM inference API using your own API key under NVIDIA's trial/enterprise service terms. | NVIDIA NIM | <https://www.nvidia.com/en-us/agreements/enterprise-services/nvidia-api-trial-service-terms/> |
| grep.app (`grep.app`) | code-search | Public open-source repository code search web endpoint. See the provider's terms before automated or commercial use. | grep.app | <https://grep.app/> |
| Open Food Facts (`world.openfoodfacts.org`) | diet-check | Food product database made available under the Open Database Licence (ODbL); user images may carry CC BY-SA 3.0. Respect rate limits and include a descriptive User-Agent. | Data from Open Food Facts contributors (ODbL) | <https://world.openfoodfacts.org/terms-of-use> |
| TheMealDB (`www.themealdb.com`) | recipe-hunt | Free recipe lookup API for personal/testing use under the free test endpoint; see provider terms for commercial licensing. | Recipes from TheMealDB | <https://www.themealdb.com/api.php> |
| MDN Web Docs (`developer.mozilla.org`) | mdn-docs | MDN search JSON index and documentation pages; documentation text is generally CC BY-SA 2.5 or MIT code samples per MDN copyright notices. | MDN Web Docs contributors | <https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Attrib_copyright_license> |
| OpenAlex (`api.openalex.org`, `openalex.org`) | paper-radar, talent-pulse | Open index of scholarly works and authors; OpenAlex states metadata is CC0 1.0 Public Domain Dedication; polite pool requests should pass a descriptive User-Agent or mailto. | OpenAlex | <https://docs.openalex.org/how-to-use-the-api/rate-limits-and-authentication> |
| Python Package Index (`pypi.org`) | pkg-radar | Public JSON API for Python package metadata; subject to PyPI Acceptable Use Policy and rate limits. | Python Package Index (PyPI) | <https://policies.python.org/pypi.org/Terms-of-Use/> |
| crates.io (`crates.io`) | pkg-radar | Public Rust crate registry API; requires a descriptive User-Agent and low request rates per crawling policy. | crates.io | <https://crates.io/policies> |
| Google Public DNS over HTTPS (`dns.google`) | domain-intel, account-intel | Public JSON DNS resolution endpoint provided by Google; subject to Google APIs Terms of Service. | Google Public DNS | <https://developers.google.com/terms> |
| RDAP directories (`rdap.org`, `rdap.verisign.com`, `rdap.markmonitor.com`) | domain-intel, account-intel | Public Registration Data Access Protocol endpoints operated by IANA bootstrap and domain registrars; usage is subject to each registry's rate limits and acceptable-use policy. | Registration data from the responding RDAP server | <https://about.rdap.org/> |
| crt.sh (`crt.sh`) | domain-intel | Public Certificate Transparency log search operated by Sectigo; best-effort public service. | crt.sh Certificate Transparency logs | <https://crt.sh/> |
| U.S. SEC EDGAR (`www.sec.gov`, `data.sec.gov`) | edgar-fx | Public U.S. Securities and Exchange Commission EDGAR JSON facts API; requires a declared User-Agent header with contact info and rate limits of at most 10 requests per second. | U.S. SEC EDGAR | <https://www.sec.gov/os/accessing-edgar-data> |
| Frankfurter ECB FX (`api.frankfurter.app`, `www.frankfurter.app`) | edgar-fx | Open-source currency conversion API publishing European Central Bank reference rates; MIT licensed server. | European Central Bank rates via Frankfurter | <https://www.frankfurter.app/docs/> |
| openFDA (`api.fda.gov`, `labels.fda.gov`) | med-lookup | Public FDA drug labels and FAERS adverse event API; U.S. government public-domain data with optional API key for higher limits. | openFDA (U.S. Food and Drug Administration) | <https://open.fda.gov/terms/> |
| ClinicalTrials.gov (`clinicaltrials.gov`) | med-lookup | Public U.S. National Library of Medicine clinical study registry v2 REST API; check NLM terms and conditions. | ClinicalTrials.gov (U.S. NLM) | <https://clinicaltrials.gov/about-site/terms-conditions> |
| OpenSky Network (`opensky-network.org`) | flight-watch | Public ADS-B flight state vectors API for non-commercial research/personal use; anonymous queries are rate-limited. | Aircraft states from The OpenSky Network | <https://opensky-network.org/about/terms-of-use> |
| AviationWeather.gov (`aviationweather.gov`) | flight-watch | NOAA/NWS Aviation Weather Center METAR API; U.S. government weather observations feed. | Aviation Weather Center (NOAA/NWS) | <https://aviationweather.gov/data/api/> |
| AviationStack (`api.aviationstack.com`) | flight-watch (optional `AVIATIONSTACK_API_KEY` only) | Optional flight status API called only when you provide your own `AVIATIONSTACK_API_KEY`; see provider terms. | AviationStack | <https://aviationstack.com/terms> |
| Lemmy (`lemmy.world`) | reddit-pulse | Public Lemmy fediverse discussion search API; instance rules and post author terms apply. | Lemmy instance contributors | <https://join-lemmy.org/docs/en/index.html> |
| Reddit OAuth (`oauth.reddit.com`, `www.reddit.com`) | reddit-pulse (optional `REDDIT_ACCESS_TOKEN` only) | Optional Reddit API integration used only when you provide your own `REDDIT_ACCESS_TOKEN`; Reddit API Terms apply. | Reddit | <https://www.redditinc.com/policies/data-api-terms> |
| Bluesky (`api.bsky.app`, `bsky.app`) | social-pulse | Public AT Protocol / Bluesky AppView search endpoint; Bluesky Terms of Service apply. | Bluesky | <https://bsky.social/about/support/tos> |
| X API (`api.x.com`, `x.com`) | social-pulse (optional `X_BEARER_TOKEN` only) | Optional X recent search endpoint used only when you provide your own `X_BEARER_TOKEN`; X Developer Terms apply. | X Corp. | <https://developer.x.com/en/developer-terms/agreement-and-policy> |
| Brave Search (`api.search.brave.com`) | account-intel (optional `BRAVE_API_KEY` only) | Optional web search API used only when you provide your own `BRAVE_API_KEY`; Brave Search API terms apply. | Brave Search | <https://brave.com/search/api/> |

## Sites only linked to

Some rows and the apps under `apps/` open a web page in your browser when you press Open:
caniuse.com, nvd.nist.gov, cve.org, npmjs.com, github.com, news.ycombinator.com, science.nasa.gov,
openstreetmap.org, doi.org, arxiv.org, www.youtube.com, stellarium-web.org, moon.nasa.gov,
isstracker.pl, globe.adsbexchange.com, and www.flightaware.com. Opening a page is your choice,
and that site's own terms and privacy policy apply. Nothing is fetched or stored by us.

The `account-intel` example also recognizes public SaaS DNS vendor markers (`aspmx.l.google.com`,
`mail.protection.outlook.com`, `okta.com`, `mail.zendesk.com`, `pm.mtasv.net`, and `vercel.com`)
by string matching DNS answers returned by your query; it never opens connections to those hosts.

## Placeholder addresses

Addresses such as `api.example.com` and `app.example.com` in templates and fixtures are
reserved example addresses (RFC 2606). They are not real services.

## Pictures in docs/images

The pictures are screenshots we took of Bolt running the example apps, and animated
recordings of the same screens.

| Picture | What it shows | Third-party content in it |
|---|---|---|
| `acme-dash-*`, `expense-tracker-*`, `pipeline-board-*`, `places-list-*`, `unit-convert-*`, `terminal-*`, `install-*` | The apps on invented sample data (labelled SAMPLE in the pictures), the install card and terminal output. | None beyond Bolt's own interface. |
| `sky-watch-*` | Live results from Open-Meteo, Launch Library 2, USGS and wheretheiss.at on the day of capture. | Facts and figures from those providers (see the table). |
| `pulse-feed-*` | Live Hacker News front-page titles and scores on the day of capture. Author user names are blurred. | Short public headlines from Hacker News posts. |

All screenshots also show Bolt's own interface, which belongs to Sparcle Inc. and is not under
the Apache License of this repository. They are illustrations only. If you are an author or
provider shown and want a picture changed or removed, write to bolt@sparcle.app.

No third-party artwork is shipped in this repository (we found no image files outside
`docs/images`). The `around` and `script-template` examples may show pictures or text from
OpenStreetMap, Wikipedia and the Art Institute when you run them live; those come from the
providers at run time and are not stored here.
