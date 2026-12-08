#!/usr/bin/env python3
"""=flight-watch [<IATA|ICAO|city|callsign> | demo]: live ADS-B ATC radar PNG + AviationWeather.gov METAR."""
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
import math
import os
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
FILE_WORDS = tuple(_PFX + w for w in ("config.json", "fixtures.json", "bolt_app_kit.py"))
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "flight-watch"
MAX_HERO_PARTS = 16

AIRPORTS = {
    "SFO": ("KSFO", "San Francisco Intl", 37.6213, -122.3790),
    "JFK": ("KJFK", "New York Kennedy", 40.6413, -73.7781),
    "LAX": ("KLAX", "Los Angeles Intl", 33.9416, -118.4085),
    "ORD": ("KORD", "Chicago O'Hare", 41.9742, -87.9073),
    "ATL": ("KATL", "Atlanta Hartsfield", 33.6407, -84.4277),
    "SEA": ("KSEA", "Seattle Tacoma", 47.4502, -122.3088),
    "BOS": ("KBOS", "Boston Logan", 42.3656, -71.0096),
    "DEN": ("KDEN", "Denver Intl", 39.8561, -104.6737),
    "DFW": ("KDFW", "Dallas Fort Worth", 32.8998, -97.0403),
    "MIA": ("KMIA", "Miami Intl", 25.7959, -80.2870),
    "EWR": ("KEWR", "Newark Liberty", 40.6895, -74.1745),
    "LHR": ("EGLL", "London Heathrow", 51.4700, -0.4543),
    "CDG": ("LFPG", "Paris Charles de Gaulle", 49.0097, 2.5479),
    "FRA": ("EDDF", "Frankfurt Main", 50.0379, 8.5622),
    "AMS": ("EHAM", "Amsterdam Schiphol", 52.3105, 4.7683),
    "ZRH": ("LSZH", "Zurich Airport", 47.4582, 8.5555),
    "MAD": ("LEMD", "Madrid Barajas", 40.4983, -3.5676),
    "DXB": ("OMDB", "Dubai Intl", 25.2532, 55.3657),
    "SIN": ("WSSS", "Singapore Changi", 1.3644, 103.9915),
    "HND": ("RJTT", "Tokyo Haneda", 35.5494, 139.7798),
    "NRT": ("RJAA", "Tokyo Narita", 35.7720, 140.3929),
    "ICN": ("RKSI", "Seoul Incheon", 37.4602, 126.4407),
    "HKG": ("VHHH", "Hong Kong Intl", 22.3080, 113.9185),
    "SYD": ("YSSY", "Sydney Kingsford Smith", -33.9399, 151.1753),
    "YYZ": ("CYYZ", "Toronto Pearson", 43.6777, -79.6248),
    "BOM": ("VABB", "Mumbai Chhatrapati", 19.0896, 72.8656),
    "DEL": ("VIDP", "Delhi Indira Gandhi", 28.5562, 77.1000),
    "BLR": ("VOBL", "Bengaluru Kempegowda", 13.1986, 77.7066),
}

RADAR_FONT = {
    "A": ("010", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"), "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"), "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"), "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"), "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "101", "110", "101", "101"), "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "111", "101", "101"), "N": ("101", "111", "111", "111", "101"),
    "O": ("010", "101", "101", "101", "010"), "P": ("110", "101", "110", "100", "100"),
    "Q": ("010", "101", "101", "011", "001"), "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"), "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"), "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "111", "111", "101"), "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"), "Z": ("111", "001", "010", "100", "111"),
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("110", "001", "010", "100", "111"), "3": ("110", "001", "010", "001", "110"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "110", "001", "110"),
    "6": ("011", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "110"),
    ":": ("000", "010", "000", "010", "000"), ".": ("000", "000", "000", "000", "010"),
    "-": ("000", "000", "111", "000", "000"), "+": ("000", "010", "111", "010", "000"),
    " ": ("000", "000", "000", "000", "000"), "/": ("001", "001", "010", "100", "100"),
}


class FlightWatchApp(object):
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

        class _SameHost(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                nu = urllib.parse.urlparse(newurl)
                if nu.scheme != "https" or nu.port not in (None, 443) or nu.hostname != urllib.parse.urlparse(req.full_url).hostname:
                    raise kit.Fail("net", "cross-host redirect blocked")
                return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)

        req = urllib.request.Request(url, headers={"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json"})
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - time.time()))
        try:
            with urllib.request.build_opener(_SameHost).open(req, timeout=tmo) as resp:
                raw = resp.read(int(self.cfg["api"]["max_bytes"]) + 1)
        except urllib.error.HTTPError as e:
            raise kit.Fail("net", "rate limited" if e.code == 429 else "HTTP %d" % e.code)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raise kit.Fail("net", "response too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def resolve_center(self, query, deadline):
        up = query.upper().strip()
        if up in AIRPORTS:
            icao, name, lat, lon = AIRPORTS[up]
            return {"code": up, "icao": icao, "name": name, "lat": lat, "lon": lon}
        for iata, (icao, name, lat, lon) in AIRPORTS.items():
            if up == icao:
                return {"code": iata, "icao": icao, "name": name, "lat": lat, "lon": lon}
        # Geocoding fallback for any city
        url = "https://geocoding-api.open-meteo.com/v1/search?name=%s&count=1&language=en" % urllib.parse.quote(query, safe="")
        try:
            geo = self.fetch_json(url, deadline)
            res = (geo or {}).get("results") or []
            if res:
                p = res[0]
                return {"code": query[:8].upper(), "icao": "", "name": "%s, %s" % (p["name"], p.get("country", "")), "lat": float(p["latitude"]), "lon": float(p["longitude"])}
        except Exception:
            pass
        icao, name, lat, lon = AIRPORTS[self.cfg["default_airport"]]
        return {"code": self.cfg["default_airport"], "icao": icao, "name": name, "lat": lat, "lon": lon, "fallback": True}

    def gather_live(self, query):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        center = self.resolve_center(query or self.cfg["default_airport"], deadline)
        lat, lon = center["lat"], center["lon"]
        dlat, dlon = 1.2, 1.2 / max(0.25, math.cos(math.radians(lat)))
        box_url = ("https://opensky-network.org/api/states/all?lamin=%.4f&lomin=%.4f&lamax=%.4f&lomax=%.4f"
                   % (lat - dlat, lon - dlon, lat + dlat, lon + dlon))
        metar_url = ("https://aviationweather.gov/api/data/metar?ids=%s&format=json" % urllib.parse.quote(center["icao"], safe="")) if center.get("icao") else ""

        os_cache = kit.Cache(APP_ID + "-opensky", 45, shape=lambda x: isinstance(x, dict))
        mx_cache = kit.Cache(APP_ID + "-metar", 120, shape=lambda x: isinstance(x, list))
        ck = "%.2f,%.2f" % (lat, lon)
        sky, sky_err = os_cache.get(ck), ""
        metar = mx_cache.get(center["icao"]) if center.get("icao") else []

        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            f_sky = ex.submit(self.fetch_json, box_url, deadline) if sky is None else None
            f_mx = ex.submit(self.fetch_json, metar_url, deadline) if (metar_url and metar is None) else None
            if f_sky:
                try:
                    sky = f_sky.result()
                    if isinstance(sky, dict):
                        os_cache.put(ck, sky)
                except Exception as e:
                    sky_err = str(e)
            if f_mx:
                try:
                    m = f_mx.result()
                    if isinstance(m, list):
                        metar = m
                        mx_cache.put(center["icao"], m)
                except Exception:
                    metar = []
        return center, sky or {}, metar or [], sky_err

    def normalize_flights(self, sky_data, center):
        lat0, lon0 = center["lat"], center["lon"]
        cos_lat = max(0.25, math.cos(math.radians(lat0)))
        out = []
        for s in (sky_data.get("states") or []):
            if not isinstance(s, list) or len(s) < 12 or s[5] is None or s[6] is None:
                continue
            flon, flat = float(s[5]), float(s[6])
            call = (str(s[1] or "").strip()) or str(s[0] or "UNKNOWN").upper()
            alt_m = s[7] if s[7] is not None else s[13]
            alt_ft = int(round(float(alt_m) * 3.28084)) if alt_m is not None else 0
            spd_kt = int(round(float(s[9]) * 1.94384)) if s[9] is not None else 0
            hdg = int(round(float(s[10]))) if s[10] is not None else 0
            vr_fpm = int(round(float(s[11]) * 196.85)) if s[11] is not None else 0
            dy_nm = (flat - lat0) * 60.0
            dx_nm = (flon - lon0) * 60.0 * cos_lat
            dist_nm = math.hypot(dx_nm, dy_nm)
            out.append({
                "icao24": str(s[0] or "").lower(),
                "callsign": call,
                "country": str(s[2] or "Unknown"),
                "lat": flat,
                "lon": flon,
                "dx_nm": dx_nm,
                "dy_nm": dy_nm,
                "dist_nm": dist_nm,
                "alt_ft": alt_ft,
                "on_ground": bool(s[8]),
                "spd_kt": spd_kt,
                "hdg": hdg,
                "vr_fpm": vr_fpm,
                "squawk": str(s[14] or "-"),
            })
        out.sort(key=lambda f: f["dist_nm"])
        return out

    def make_png(self, width, height, buf):
        raw = bytearray()
        stride = width * 3
        for y in range(height):
            raw.append(0)
            s = y * stride
            raw.extend(buf[s: s + stride])

        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")

    def render_radar_png(self, center, flights, selected_icao=None, metar=None):
        W, H = 440, 220
        buf = bytearray(W * H * 3)
        for i in range(W * H):
            buf[i * 3], buf[i * 3 + 1], buf[i * 3 + 2] = 7, 16, 20

        def put(x, y, rgb):
            if 0 <= x < W and 0 <= y < H:
                idx = (y * W + x) * 3
                buf[idx], buf[idx + 1], buf[idx + 2] = rgb[0], rgb[1], rgb[2]

        def line(x0, y0, x1, y1, rgb):
            x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
            dx, dy = abs(x1 - x0), -abs(y1 - y0)
            sx = 1 if x0 < x1 else -1
            sy = 1 if y0 < y1 else -1
            err = dx + dy
            while True:
                put(x0, y0, rgb)
                if x0 == x1 and y0 == y1:
                    break
                e2 = 2 * err
                if e2 >= dy:
                    err += dy
                    x0 += sx
                if e2 <= dx:
                    err += dx
                    y0 += sy

        def circle(cx, cy, r, rgb):
            x, y, err = r, 0, 1 - r
            while x >= y:
                for px, py in ((cx + x, cy + y), (cx + y, cy + x), (cx - y, cy + x), (cx - x, cy + y),
                               (cx - x, cy - y), (cx - y, cy - x), (cx + y, cy - x), (cx + x, cy - y)):
                    put(px, py, rgb)
                y += 1
                if err < 0:
                    err += 2 * y + 1
                else:
                    x -= 1
                    err += 2 * (y - x + 1)

        def disc(cx, cy, r, rgb):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r:
                        put(int(round(cx)) + dx, int(round(cy)) + dy, rgb)

        def text(x0, y0, s, rgb, scale=1):
            cx = x0
            for ch in str(s).upper():
                g = RADAR_FONT.get(ch)
                if g:
                    for ry, row in enumerate(g):
                        for rx, bit in enumerate(row):
                            if bit == "1":
                                for sy in range(scale):
                                    for sx in range(scale):
                                        put(cx + rx * scale + sx, y0 + ry * scale + sy, rgb)
                cx += 4 * scale

        cx, cy, R = 128, 110, 94
        max_nm = 75.0
        for ring_nm, col in ((75, (28, 86, 68)), (50, (20, 62, 50)), (25, (20, 62, 50))):
            circle(cx, cy, int(R * ring_nm / max_nm), col)
        for i in range(-R, R + 1, 5):
            put(cx + i, cy, (20, 58, 48))
            put(cx, cy + i, (20, 58, 48))
        text(cx - 2, cy - R - 8, "N", (95, 200, 155))
        text(cx - 2, cy + R + 3, "S", (95, 200, 155))
        text(cx + R + 4, cy - 2, "E", (95, 200, 155))
        text(cx - R - 8, cy - 2, "W", (95, 200, 155))
        # Center airport cross beacon
        line(cx - 4, cy, cx + 4, cy, (220, 240, 235))
        line(cx, cy - 4, cx, cy + 4, (220, 240, 235))
        text(cx + 6, cy + 6, center["icao"] or center["code"], (170, 225, 200))

        # Plot aircraft
        for fl in flights[:40]:
            fx = cx + fl["dx_nm"] * (R / max_nm)
            fy = cy - fl["dy_nm"] * (R / max_nm)
            if (fx - cx) ** 2 + (fy - cy) ** 2 > (R + 6) ** 2:
                continue
            is_sel = selected_icao and fl["icao24"] == selected_icao
            if is_sel:
                col = (255, 215, 72)
            elif fl["on_ground"]:
                col = (120, 138, 145)
            elif fl["alt_ft"] < 10000:
                col = (75, 230, 150)
            elif fl["alt_ft"] < 28000:
                col = (85, 210, 250)
            else:
                col = (240, 185, 95)

            rad = math.radians(fl["hdg"])
            vlen = 14 if is_sel else 8
            line(fx, fy, fx + vlen * math.sin(rad), fy - vlen * math.cos(rad), col)
            disc(fx, fy, 2 if is_sel else 1, col)
            if is_sel:
                circle(int(round(fx)), int(round(fy)), 7, (255, 215, 72))
                text(int(round(fx)) + 9, int(round(fy)) - 3, fl["callsign"], (255, 230, 120))
            elif len(flights) <= 18 or fl["dist_nm"] < 42:
                text(int(round(fx)) + 4, int(round(fy)) - 2, fl["callsign"][:7], col)

        # Sidebar telemetry
        sx0 = 244
        text(sx0, 12, center["code"][:8], (120, 240, 185), scale=2)
        text(sx0, 30, center["name"][:18], (190, 225, 215))
        text(sx0, 44, "TRAFFIC %d IN 75NM" % len(flights), (140, 210, 185))
        if metar:
            m = metar[0]
            text(sx0, 60, "CAT %s  %sC" % (m.get("fltCat", "-"), m.get("temp", "-")), (255, 218, 110))
            text(sx0, 72, "WIND %s/%sKT" % (m.get("wdir", "-"), m.get("wspd", "-")), (155, 215, 195))
            text(sx0, 84, "VIS %s SM" % m.get("visib", "-"), (155, 215, 195))

        sel = next((f for f in flights if f["icao24"] == selected_icao), None)
        if sel:
            text(sx0, 108, sel["callsign"], (255, 225, 95), scale=2)
            text(sx0, 126, "ALT %d FT" % sel["alt_ft"], (235, 245, 240))
            text(sx0, 138, "SPD %d KT" % sel["spd_kt"], (235, 245, 240))
            text(sx0, 150, "HDG %03d  VS %+d" % (sel["hdg"], sel["vr_fpm"]), (235, 245, 240))
            text(sx0, 162, "RNG %.1f NM" % sel["dist_nm"], (140, 225, 190))

        text(sx0, 204, "GREEN <10K  CYAN 10-28K", (80, 145, 128))
        return self.make_png(W, H, buf)

    def hero_wrap(self, png_bytes, alt, caption, credit):
        try:
            f = kit.hero_fields(png_bytes)
            f["hero_alt"] = alt
            f["hero_caption"] = caption
            f["hero_credit"] = credit
            return f
        except kit.KitError:
            return {}

    def build_rows(self, center, flights, metar, sky_err, av_key):
        rows = []
        m0 = metar[0] if metar else {}
        flt_cat = m0.get("fltCat", "INFO")
        raw_metar = m0.get("rawOb", "METAR not available for this coordinate.")
        ov_png = self.render_radar_png(center, flights, None, metar)
        err_note = ("\n\nNote from OpenSky ADS-B: `%s`" % sky_err) if sky_err else ""
        key_note = "AVIATIONSTACK_API_KEY configured for extended route lookups." if av_key else "Optional key slot: set AVIATIONSTACK_API_KEY in ~/.config/flight-watch/.env for airline schedules."
        rows.append(kit.safe_row(
            "%s Airspace Radar (%d flights)" % (center["code"], len(flights)),
            "%s - %s - %s" % (center["name"], flt_cat, m0.get("visib", "-") + " SM" if m0 else "OpenSky ADS-B"),
            icon="Crosshair",
            badge=str(flt_cat)[:10],
            open_url="https://globe.adsbexchange.com/?lat=%.3f&lon=%.3f&zoom=9" % (center["lat"], center["lon"]),
            copy_raw=raw_metar,
            body="Airport/Zone: **%s (%s)** at `%.3f, %.3f`\nLive ADS-B targets within 75 NM: **%d**\n\n**METAR:** `%s`%s\n\n_%s_"
                 % (center["name"], center["icao"] or center["code"], center["lat"], center["lon"], len(flights), raw_metar, err_note, key_note),
            **self.hero_wrap(ov_png, "ATC radar scope for %s" % center["code"], "%s | %d active targets" % (center["name"], len(flights)), "OpenSky Network + AviationWeather.gov"),
        ))
        for fl in flights[:9]:
            f_png = self.render_radar_png(center, flights, fl["icao24"], metar)
            v_str = "GND" if fl["on_ground"] else ("%d ft" % fl["alt_ft"])
            rows.append(kit.safe_row(
                "%s (%s)" % (fl["callsign"], fl["country"]),
                "%s - %d kt - hdg %03d - %.1f NM out" % (v_str, fl["spd_kt"], fl["hdg"], fl["dist_nm"]),
                icon="Navigation",
                badge="%d KT" % fl["spd_kt"],
                open_url="https://www.flightaware.com/live/flight/%s" % urllib.parse.quote(fl["callsign"], safe=""),
                copy_raw="%s %s %dkt %03ddeg" % (fl["callsign"], v_str, fl["spd_kt"], fl["hdg"]),
                body="- **Callsign:** `%s` (ICAO24 `%s`)\n- **Origin:** %s\n- **Altitude:** %s\n- **Speed:** %d kt | **Heading:** %03d deg | **Vert Rate:** %+d fpm\n- **Range from %s:** %.1f NM | **Squawk:** `%s`"
                     % (fl["callsign"], fl["icao24"], fl["country"], v_str, fl["spd_kt"], fl["hdg"], fl["vr_fpm"], center["code"], fl["dist_nm"], fl["squawk"]),
                **self.hero_wrap(f_png, "Radar highlight for %s" % fl["callsign"], "%s | %s at %d kt" % (fl["callsign"], v_str, fl["spd_kt"]), "OpenSky ADS-B target"),
            ))
        return rows

    def emit_yaml(self):
        app = self.cfg["app"]
        words = " ".join("{{scripts_dir}}/%s" % f for f in FILE_WORDS)
        src = kit.hero_src_template(MAX_HERO_PARTS)
        lines = [
            "# Generated by: python3 scripts/%s --emit-yaml" % _SELF,
            "schema_version: 1",
            "runtime: bridge",
            "id: %s" % APP_ID,
            "chip: %s" % APP_ID,
            'title: "%s"' % app["title"].replace('"', '\\"'),
            "icon: %s" % app["icon"],
            'description: "%s"' % app["description"].replace('"', '\\"'),
            'placeholder_examples: ["SFO", "JFK", "LHR", "Tokyo", "demo"]',
            "emits: Generic",
            "args:",
            '  - { name: q1, from: "query.word(0)", default: "-" }',
            '  - { name: q2, from: "query.word(1)", default: "-" }',
            '  - { name: q3, from: "query.word(2)", default: "-" }',
            "bridge:",
            "  command:",
            '    macos: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} {{q3}} %s"' % (_SELF, words),
            '    linux: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} {{q3}} %s"' % (_SELF, words),
            "  parse: json",
            "  timeout_seconds: 18",
            "presentation:",
            "  widget: list",
            "  title_field: title",
            "  subtitle_field: subtitle",
            "  right_widget:",
            "    kind: entity_preview",
            "    mode: selected_row",
            "    bind:",
            "      hero:",
            '        src: "%s"' % src,
            '        alt: "{{row.hero_alt}}"',
            '        caption: "{{row.hero_caption}}"',
            '        credit: "{{row.hero_credit}}"',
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
        query = self.parse_args(argv)
        av_sec = kit.get_secret(APP_ID, "AVIATIONSTACK_API_KEY")
        av_key = (av_sec.value or "") if av_sec else ""
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or query == "demo":
            fx = self.load_fixtures()
            ap = fx["airport"]
            center = {"code": ap["iata"], "icao": ap["icao"], "name": ap["name"], "lat": ap["lat"], "lon": ap["lon"]}
            flights = self.normalize_flights(fx["opensky"], center)
            kit.emit(self.build_rows(center, flights, fx["metar"], "", av_key))
        center, sky, metar, sky_err = self.gather_live(query or self.cfg["default_airport"])
        flights = self.normalize_flights(sky, center)
        kit.emit(self.build_rows(center, flights, metar, sky_err, av_key))


if __name__ == "__main__":
    kit.run_guarded(FlightWatchApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
