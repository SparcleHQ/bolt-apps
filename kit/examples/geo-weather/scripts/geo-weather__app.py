#!/usr/bin/env python3
"""=geo-weather <city | demo>: live Open-Meteo 5-day forecast + Air Quality (PM2.5, UV, US AQI)."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "geo-weather"
WMO = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 51: "Light drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain", 71: "Light snow", 73: "Snow", 80: "Showers", 95: "Thunderstorm"}


class GeoWeatherApp(object):
    def __init__(self):
        with open(os.path.join(HERE, _PFX + "config.json"), "r", encoding="utf-8") as f:
            self.cfg = json.load(f)

    def parse_args(self, argv):
        args = list(argv[1:])
        n = len(FILE_WORDS)
        if len(args) >= n and [os.path.basename(x) for x in args[-n:]] == list(FILE_WORDS):
            args = args[:-n]
        return " ".join(w for w in args if w and w != "-").strip()

    def load_fixtures(self):
        with open(os.path.join(HERE, _PFX + "fixtures.json"), "r", encoding="utf-8") as f:
            return json.load(f)

    def fetch_json(self, url, deadline):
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

        req = urllib.request.Request(url, headers={"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json"})
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - time.time()))
        try:
            with urllib.request.build_opener(_SH).open(req, timeout=tmo) as resp:
                raw = resp.read(int(self.cfg["api"]["max_bytes"]) + 1)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raise kit.Fail("net", "too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def gather_city(self, place, deadline):
        la, lo = float(place["latitude"]), float(place["longitude"])
        w_url = "https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f&current=temperature_2m,apparent_temperature,wind_speed_10m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&forecast_days=5&timezone=auto" % (la, lo)
        a_url = "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=%.4f&longitude=%.4f&current=us_aqi,pm2_5,uv_index" % (la, lo)
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            fw, fa = ex.submit(self.fetch_json, w_url, deadline), ex.submit(self.fetch_json, a_url, deadline)
            try:
                w = fw.result() or {}
            except Exception:
                w = {}
            try:
                aq = fa.result() or {}
            except Exception:
                aq = {}
        return {"place": place, "wx": w, "aq": aq}

    def gather_live(self, q):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        try:
            geo = self.fetch_json("https://geocoding-api.open-meteo.com/v1/search?name=%s&count=4&language=en" % urllib.parse.quote(q, safe=""), deadline)
        except Exception:
            return []
        places = (geo or {}).get("results") or []
        if not places:
            return []
        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            return [f.result() for f in [ex.submit(self.gather_city, p, deadline) for p in places[:3]]]

    def to_rows(self, items):
        rows = []
        for it in items:
            p = it["place"]
            cur = (it.get("wx") or {}).get("current") or {}
            dy = (it.get("wx") or {}).get("daily") or {}
            aqc = (it.get("aq") or {}).get("current") or {}
            cond = WMO.get(int(cur.get("weather_code", 0)), "Clear")
            temp = cur.get("temperature_2m", "-")
            wind = cur.get("wind_speed_10m", "-")
            aqi = aqc.get("us_aqi", "-")
            pm25 = aqc.get("pm2_5", "-")
            uv = aqc.get("uv_index", "-")
            title = "%s, %s (%s C - %s)" % (p.get("name"), p.get("country", ""), temp, cond)
            sub = "US AQI %s - PM2.5 %s - UV %s - Wind %s km/h" % (aqi, pm25, uv, wind)
            days = dy.get("time") or []
            hi = dy.get("temperature_2m_max") or []
            lo = dy.get("temperature_2m_min") or []
            pop = dy.get("precipitation_probability_max") or []
            tbl = ["| Date | High / Low | Rain % |", "|---|---|---|"]
            for i in range(min(5, len(days), len(hi), len(lo))):
                tbl.append("| %s | %.0f C / %.0f C | %s%% |" % (days[i], float(hi[i]), float(lo[i]), pop[i] if i < len(pop) else 0))
            body = "**Now:** %s C (%s), Wind %s km/h | **US AQI:** %s | **PM2.5:** %s ug/m3 | **UV:** %s\n\n%s" % (temp, cond, wind, aqi, pm25, uv, "\n".join(tbl))
            rows.append(kit.safe_row(
                title, sub, icon="CloudSun", badge="%s C" % temp,
                open_url="https://open-meteo.com/",
                copy_raw="%s: %s C %s, US AQI %s" % (p.get("name"), temp, cond, aqi),
                body=body,
            ))
        return rows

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
            'placeholder_examples: ["Tokyo", "San Francisco", "London", "demo"]',
            "emits: Generic",
            "args:",
            '  - { name: q1, from: "query.word(0)", default: "-" }',
            '  - { name: q2, from: "query.word(1)", default: "-" }',
            "bridge:",
            "  command:",
            '    macos: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} %s"' % (_SELF, words),
            '    linux: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} %s"' % (_SELF, words),
            "  parse: json",
            "  timeout_seconds: 16",
            "presentation:",
            "  widget: list",
            "  title_field: title",
            "  subtitle_field: subtitle",
            "  right_widget:",
            "    kind: markdown",
            "    mode: selected_row",
            "    bind:",
            '      title: "{{row.title}}"',
            '      subtitle: "{{row.subtitle}}"',
            '      body: "{{row.body}}"',
            "      actions: [open, copy]",
            "actions:",
            '  - { id: open, kind: url, target: row, label: Open, url_template: "{{row.open_url}}" }',
            '  - { id: copy, kind: composer, target: row, label: Copy, insert: "{{row.copy_text}}" }',
        ]
        return "\n".join(lines) + "\n"

    def main(self, argv):
        if "--emit-yaml" in argv:
            sys.stdout.write(self.emit_yaml())
            return
        q = self.parse_args(argv)
        if not q:
            kit.emit([kit.row("Type a city for weather & air quality", "Fetches Open-Meteo 5-day forecast + US AQI + PM2.5 + UV (e.g. Tokyo, London, demo)", icon="Search", copy=False, open_url="https://open-meteo.com/", body="Live 5-day forecast + Air Quality from Open-Meteo.\n\n- Examples: `Tokyo`, `San Francisco`, `London`, `demo`")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.to_rows(self.load_fixtures()["cities"]))
        res = self.gather_live(q)
        if not res:
            msg = 'No geocoding match for "%s"' % q
            kit.emit([kit.row("City not found", msg, icon="Search", copy=False, open_url="https://open-meteo.com/", body=msg)])
        kit.emit(self.to_rows(res))


if __name__ == "__main__":
    kit.run_guarded(GeoWeatherApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
