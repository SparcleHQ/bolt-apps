#!/usr/bin/env python3
"""=cloud-status [overview | map | about | demo]: live parallel Atlassian Statuspage monitor across 7 cloud vendors."""
import os as _os
import sys as _sys

_sys.dont_write_bytecode = True
_SELF = _os.path.basename(__file__)
_PFX = _SELF.partition("__")[0] + "__" if "__" in _SELF else ""
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("bolt_app_kit", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), _PFX + "bolt_app_kit.py"))
kit = _sys.modules.get("bolt_app_kit")
if kit is None and _os.path.exists(_spec.origin):
    kit = _ilu.module_from_spec(_spec)
    _sys.modules["bolt_app_kit"] = kit
    _spec.loader.exec_module(kit)
elif kit is None and _os.path.isdir(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "bolt_app_kit")):
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    import bolt_app_kit as kit
elif kit is None:
    raise SystemExit("script files must be named <app id>__<name>: this one is %s and %s was not found beside it." % (_SELF, _PFX + "bolt_app_kit.py"))

import concurrent.futures as cf
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FILE_WORDS = tuple(_PFX + w for w in ("config.json", "fixtures.json", "bolt_app_kit.py"))
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "cloud-status"

PROVIDERS = [
    ("github", "GitHub", "DevOps", "https://www.githubstatus.com/api/v2/summary.json", ["cloudflare"]),
    ("cloudflare", "Cloudflare", "Edge", "https://www.cloudflarestatus.com/api/v2/summary.json", []),
    ("openai", "OpenAI", "AI API", "https://status.openai.com/api/v2/summary.json", ["cloudflare"]),
    ("datadog", "Datadog", "Observability", "https://status.datadoghq.com/api/v2/summary.json", ["github", "cloudflare"]),
    ("vercel", "Vercel", "Hosting", "https://www.vercel-status.com/api/v2/summary.json", ["github", "cloudflare"]),
    ("linear", "Linear", "Issue Track", "https://linearstatus.com/api/v2/summary.json", ["github", "vercel"]),
    ("atlassian", "Atlassian", "Collaboration", "https://status.atlassian.com/api/v2/summary.json", ["cloudflare"]),
]


class CloudStatusApp(object):
    def __init__(self):
        with open(os.path.join(HERE, _PFX + "config.json"), "r", encoding="utf-8") as f:
            self.cfg = json.load(f)

    def parse_args(self, argv):
        args = list(argv[1:])
        n = len(FILE_WORDS)
        if len(args) >= n and [os.path.basename(x) for x in args[-n:]] == list(FILE_WORDS):
            args = args[:-n]
        words = [w for w in args if w and w != "-"]
        view = words[0] if words else "overview"
        if view not in ("overview", "map", "about"):
            if view == "demo":
                return "overview", "demo"
            return "overview", view
        arg = words[1] if len(words) > 1 else ""
        return view, arg

    def load_fixtures(self):
        with open(os.path.join(HERE, _PFX + "fixtures.json"), "r", encoding="utf-8") as f:
            return json.load(f)

    def fetch_one(self, pid, name, url, deadline):
        hosts = tuple(self.cfg["hosts"])
        u = urllib.parse.urlparse(url)
        if u.scheme != "https" or u.port not in (None, 443) or u.hostname not in hosts:
            raise kit.Fail("net", "host not allowed")

        class _SH(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, h, newurl):
                nu = urllib.parse.urlparse(newurl)
                if nu.scheme != "https" or nu.port not in (None, 443) or nu.hostname != urllib.parse.urlparse(req.full_url).hostname:
                    raise kit.Fail("net", "redirect blocked")
                return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, h, newurl)

        t0 = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json"})
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - t0))
        try:
            with urllib.request.build_opener(_SH).open(req, timeout=tmo) as resp:
                raw = resp.read(int(self.cfg["api"]["max_bytes"]) + 1)
            ms = int(round((time.time() - t0) * 1000))
            d = json.loads(raw.decode("utf-8", "replace"))
            st = d.get("status") or {}
            ind = st.get("indicator") or "none"
            desc = st.get("description") or "Operational"
            comps = d.get("components") or []
            degraded = [c.get("name", "component") for c in comps if c.get("status") not in (None, "operational")]
            incs = d.get("incidents") or []
            page_url = (d.get("page") or {}).get("url") or ("https://" + u.hostname)
            return {"id": pid, "name": name, "ok": True, "indicator": ind, "desc": desc, "ms": ms, "degraded": degraded[:4], "incidents": len(incs), "url": page_url, "comp_count": len(comps)}
        except Exception as e:
            return {"id": pid, "name": name, "ok": False, "indicator": "unknown", "desc": str(e)[:60], "ms": 0, "degraded": [], "incidents": 0, "url": "https://" + u.hostname, "comp_count": 0}

    def gather_live(self):
        cache = kit.Cache(APP_ID + "-v2", 45, shape=lambda x: isinstance(x, list))
        hit = cache.get("all")
        if hit is not None:
            return hit
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        with cf.ThreadPoolExecutor(max_workers=7) as ex:
            res = [f.result() for f in [ex.submit(self.fetch_one, pid, name, url, deadline) for pid, name, _, url, _ in PROVIDERS]]
        cache.put("all", res)
        return res

    def build_rows(self, view, vendors):
        degraded_v = [v for v in vendors if v.get("indicator") not in ("none", "operational")]
        up_count = len([v for v in vendors if v.get("ok") and v.get("indicator") == "none"])
        if view == "map":
            by_id = dict((v["id"], v) for v in vendors)
            rows = [kit.row("Back", "Return to tabs overview", icon="arrow-left", nav={"back": True}, copy=False, id="back", name="Back", state="ok", calls="", group="Nav")]
            for pid, name, grp, _, calls in PROVIDERS:
                v = by_id.get(pid) or {}
                ind = v.get("indicator", "unknown")
                st = "ok" if ind == "none" else ("warn" if ind == "minor" else "error")
                rows.append(kit.safe_row(
                    name, v.get("desc", "Operational"), icon="Wifi",
                    open_url=v.get("url", ""),
                    copy_raw="%s: %s" % (name, v.get("desc", "")),
                    id=pid, name=name, state=st, calls=",".join(calls), group=grp,
                ))
            return rows

        if view == "about":
            return [kit.row("Back", "Return to overview", icon="arrow-left", nav={"back": True}, copy=False)] + [
                kit.safe_row(
                    v["name"], "%s (%d components, %d ms)" % (v["desc"], v.get("comp_count", 0), v.get("ms", 0)),
                    icon="Activity",
                    badge="OK" if v["indicator"] == "none" else v["indicator"].upper()[:10],
                    open_url=v["url"],
                    copy_raw="%s - %s" % (v["name"], v["url"]),
                    tile=kit.tile(v["name"], v.get("ms", 0), "ms", 1000, note=v["desc"]),
                    body="**Status:** %s\n**Components:** %d | **API Latency:** %d ms\n**Degraded components:** %s\n**Active incidents:** %d"
                         % (v["desc"], v.get("comp_count", 0), v.get("ms", 0), ", ".join(v.get("degraded") or ["None"]), v.get("incidents", 0)),
                )
                for v in vendors
            ]

        # overview (tabs: Health KPI tiles, Vendors table, Active Incidents table)
        tbl = []
        for v in vendors:
            flag = "ok" if v["indicator"] == "none" else ("warn" if v["indicator"] == "minor" else "bad")
            tbl.append({"vendor": v["name"], "status": v["desc"][:36], "ms": v.get("ms", 0), "comps": v.get("comp_count", 0), "flag": flag, "inc": v.get("incidents", 0)})
        tiles = [
            {"kpi_label": "Healthy vendors", "kpi_value": up_count, "kpi_unit": "/7", "kpi_max": 7, "kpi_note": "live Statuspage feeds", "kpi_visual": "ring"},
            {"kpi_label": "Degraded / Watch", "kpi_value": len(degraded_v), "kpi_unit": "", "kpi_max": 7, "kpi_note": "active alerts", "kpi_visual": "bar"},
            {"kpi_label": "Mean latency", "kpi_value": int(round(sum(v.get("ms", 0) for v in vendors) / max(1, len(vendors)))), "kpi_unit": "ms", "kpi_max": 1000, "kpi_note": "Statuspage HTTP RTT", "kpi_visual": "bar"},
        ]
        avail_pct = round(100.0 * up_count / max(1, len(vendors)), 1)
        data_blob = {"tiles": tiles, "vendors": tbl, "inc": [r for r in tbl if r["flag"] != "ok"] or [{"vendor": "All tracked vendors", "status": "All systems operational", "ms": 0, "comps": sum(v.get("comp_count", 0) for v in vendors), "flag": "ok", "inc": 0}]}
        return [
            kit.safe_row(
                "Cloud Health Summary (%d/7 operational)" % up_count,
                "%d degraded or monitoring across live Statuspage feeds" % len(degraded_v),
                icon="Activity",
                badge="LIVE",
                open_url="https://www.githubstatus.com/",
                copy_raw="%d/7 operational across GitHub, Cloudflare, OpenAI, Datadog, Vercel, Linear, Atlassian" % up_count,
                manifest_actions=2,
                data=data_blob,
                gavail=avail_pct,
            ),
            kit.row("Dependency Map", "Live provider health plotted on service graph", icon="GitMerge", nav={"view": "map"}, copy=False, manifest_actions=2, data=data_blob, gavail=avail_pct),
            kit.row("Vendor Breakdown (7 providers)", "Enter for per-vendor latency and component drill-down", icon="Wifi", nav={"view": "about"}, copy=False, manifest_actions=2, data=data_blob, gavail=avail_pct),
        ]

    def emit_yaml(self):
        app = self.cfg["app"]
        words = " ".join("{{scripts_dir}}/%s" % f for f in FILE_WORDS)
        lines = [
            "# Generated by: python3 scripts/%s --emit-yaml" % _SELF,
            "schema_version: 1",
            "runtime: bridge",
            "id: %s" % APP_ID,
            "chip: %s" % APP_ID,
            'title: "%s"' % app["title"].replace('"', '\"'),
            "icon: %s" % app["icon"],
            'description: "%s"' % app["description"].replace('"', '\"'),
            'placeholder_examples: ["Enter for live status", "map", "about", "demo"]',
            "emits: Generic",
            "args:",
            '  - { name: view, from: "query.word(0)", default: overview }',
            '  - { name: arg, from: "query.word(1)", default: "-" }',
            "bridge:",
            "  command:",
            '    macos: "python3 {{scripts_dir}}/%s {{view}} {{arg}} %s"' % (_SELF, words),
            '    linux: "python3 {{scripts_dir}}/%s {{view}} {{arg}} %s"' % (_SELF, words),
            "  parse: json",
            "  timeout_seconds: 16",
            "presentation:",
            "  widget: list",
            "  title_field: title",
            "  subtitle_field: subtitle",
            "  view_arg: view",
            "  right_widget:",
            "    kind: tabs",
            "    mode: list_data",
            "    bind:",
            "      tabs:",
            '        - { label: "Health", widget: { kind: "stack", mode: "list_data", bind: { children: [{ kind: "cards", bind: { layout: "tiles", visual_from: "kpi_visual", title: "{{row.kpi_label}}", value: "{{row.kpi_value}}", unit: "{{row.kpi_unit}}", max: "{{row.kpi_max}}", subtitle: "{{row.kpi_note}}", from: { set: "tiles" } } }, { kind: "gauge", mode: "selected_row", bind: { value: "{{row.gavail}}", min: 0.0, max: 100.0, label: "Providers operational", unit: "%", shape: "half", thresholds: [{ at: 70.0, label: "Degraded", tone: "warn" }, { at: 99.0, label: "All Up", tone: "ok" }] } }] } } }',
            '        - { label: "Providers", count_from: { set: "vendors" }, widget: { kind: "stack", mode: "list_data", bind: { children: [{ kind: "table", bind: { columns: [{ field: "vendor", label: "Vendor", total: "count" }, { field: "status", label: "Status" }, { field: "ms", label: "Latency", align: "right", format: "number", unit: "ms", bars: true }, { field: "flag", label: "State", mark: "tone" }], from: { set: "vendors" }, totals_label: "Providers" } }] } } }',
            '        - { label: "Alerts", count_from: { set: "inc" }, status: "critical", widget: { kind: "stack", mode: "list_data", bind: { children: [{ kind: "table", bind: { columns: [{ field: "vendor", label: "Vendor" }, { field: "status", label: "Notice" }, { field: "inc", label: "Incidents", align: "right", format: "number" }], from: { set: "inc" } } }] } } }',
            "  views:",
            "    overview: {}",
            "    map:",
            "      right_widget:",
            "        kind: graph",
            "        mode: list_data",
            "        bind:",
            '          id: "id"',
            '          label: "name"',
            '          status: "state"',
            '          to: "calls"',
            '          group: "group"',
            '          title: "Cloud provider dependency map"',
            "    about:",
            "      right_widget:",
            "        kind: entity_preview",
            "        mode: selected_row",
            "        bind:",
            '          title: "{{row.title}}"',
            '          subtitle: "{{row.subtitle}}"',
            "          tiles_above:",
            '            title: "{{row.kpi_label}}"',
            '            value: "{{row.kpi_value}}"',
            '            unit: "{{row.kpi_unit}}"',
            '            max: "{{row.kpi_max}}"',
            '            subtitle: "{{row.kpi_note}}"',
            '          body: "{{row.body}}"',
            "          actions: [open, copy]",
            "actions:",
            '  - { id: open, kind: url, target: row, label: Open, url_template: "{{row.open_url}}" }',
            '  - { id: copy, kind: composer, target: row, label: Copy, insert: "{{row.copy_text}}" }',
        ]
        return "\n".join(lines) + "\n"

    def main(self, argv):
        if "--emit-yaml" in argv:
            sys.stdout.write(self.emit_yaml())
            return
        view, arg = self.parse_args(argv)
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or arg == "demo":
            vendors = self.load_fixtures()["vendors"]
        else:
            vendors = self.gather_live()
        kit.emit(self.build_rows(view, vendors))


if __name__ == "__main__":
    kit.run_guarded(CloudStatusApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
