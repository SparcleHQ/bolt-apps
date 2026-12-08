#!/usr/bin/env python3
"""=star-watch [<city> | demo]: live all-sky planisphere PNG canvas, constellations, Moon/planets, seeing & ISS."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "star-watch"
MAX_HERO_PARTS = 16

FONT_3X5 = {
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
    "-": ("000", "000", "111", "000", "000"), "%": ("101", "001", "010", "100", "101"),
    " ": ("000", "000", "000", "000", "000"), "/": ("001", "001", "010", "100", "100"),
}

STARS = [
    ("Sirius", 6.752, -16.716, -1.46, (190, 220, 255)),
    ("Canopus", 6.399, -52.696, -0.74, (255, 245, 225)),
    ("Arcturus", 14.261, 19.182, -0.05, (255, 200, 145)),
    ("Vega", 18.616, 38.784, 0.03, (200, 225, 255)),
    ("Capella", 5.278, 45.998, 0.08, (255, 236, 175)),
    ("Rigel", 5.242, -8.202, 0.13, (175, 210, 255)),
    ("Procyon", 7.655, 5.225, 0.34, (255, 246, 220)),
    ("Betelgeuse", 5.919, 7.407, 0.42, (255, 165, 115)),
    ("Achernar", 1.629, -57.237, 0.46, (180, 210, 255)),
    ("Altair", 19.846, 8.868, 0.76, (220, 235, 255)),
    ("Aldebaran", 4.599, 16.509, 0.86, (255, 185, 125)),
    ("Antares", 16.490, -26.432, 0.96, (255, 145, 105)),
    ("Spica", 13.420, -11.161, 0.97, (170, 205, 255)),
    ("Pollux", 7.755, 28.026, 1.14, (255, 212, 160)),
    ("Fomalhaut", 22.961, -29.622, 1.16, (215, 232, 255)),
    ("Deneb", 20.691, 45.280, 1.25, (210, 230, 255)),
    ("Regulus", 10.139, 11.967, 1.35, (185, 215, 255)),
    ("Castor", 7.577, 31.888, 1.58, (215, 232, 255)),
    ("Bellatrix", 5.419, 6.350, 1.64, (180, 210, 255)),
    ("Elnath", 5.438, 28.608, 1.65, (185, 215, 255)),
    ("Alnilam", 5.603, -1.202, 1.69, (180, 215, 255)),
    ("Alnitak", 5.679, -1.943, 1.77, (175, 210, 255)),
    ("Mintaka", 5.533, -0.299, 2.23, (175, 210, 255)),
    ("Saiph", 5.796, -9.670, 2.09, (180, 212, 255)),
    ("Dubhe", 11.062, 61.751, 1.79, (255, 218, 165)),
    ("Merak", 11.031, 56.382, 2.37, (220, 235, 255)),
    ("Phecda", 11.897, 53.695, 2.44, (220, 235, 255)),
    ("Megrez", 12.257, 57.033, 3.31, (220, 235, 255)),
    ("Alioth", 12.900, 55.960, 1.77, (215, 232, 255)),
    ("Mizar", 13.399, 54.925, 2.04, (220, 235, 255)),
    ("Alkaid", 13.792, 49.313, 1.86, (180, 212, 255)),
    ("Polaris", 2.530, 89.264, 1.98, (255, 244, 210)),
    ("Schedar", 0.675, 56.537, 2.23, (255, 212, 160)),
    ("Caph", 0.153, 59.150, 2.27, (255, 240, 200)),
    ("Gamma Cas", 0.945, 60.717, 2.47, (180, 212, 255)),
    ("Ruchbah", 1.430, 60.235, 2.68, (215, 232, 255)),
    ("Segin", 1.906, 63.670, 3.37, (190, 215, 255)),
    ("Sadr", 20.370, 40.257, 2.20, (255, 240, 205)),
    ("Gienah Cyg", 20.770, 33.970, 2.46, (255, 222, 170)),
    ("Delta Cyg", 19.750, 45.131, 2.87, (210, 230, 255)),
    ("Albireo", 19.512, 27.960, 3.08, (255, 218, 160)),
    ("Shaula", 17.560, -37.104, 1.62, (180, 212, 255)),
    ("Dschubba", 16.005, -22.622, 2.32, (180, 210, 255)),
    ("Sargas", 17.622, -42.998, 1.87, (255, 240, 205)),
    ("Algieba", 10.333, 19.841, 2.08, (255, 215, 165)),
    ("Denebola", 11.818, 14.572, 2.13, (220, 235, 255)),
    ("Zosma", 11.235, 20.524, 2.56, (220, 235, 255)),
    ("Alpheratz", 0.140, 29.091, 2.06, (200, 225, 255)),
    ("Scheat", 23.063, 28.083, 2.42, (255, 175, 125)),
    ("Markab", 23.079, 15.205, 2.49, (215, 232, 255)),
    ("Algenib", 0.221, 15.184, 2.83, (185, 215, 255)),
    ("Nath", 5.438, 28.608, 1.65, (190, 218, 255)),
    ("Alcyone", 3.791, 24.105, 2.87, (185, 215, 255)),
]

CONSTELLATIONS = {
    "Orion": [("Betelgeuse", "Bellatrix"), ("Bellatrix", "Mintaka"), ("Mintaka", "Alnilam"), ("Alnilam", "Alnitak"), ("Alnitak", "Betelgeuse"), ("Bellatrix", "Rigel"), ("Alnitak", "Saiph"), ("Rigel", "Saiph")],
    "Ursa Major": [("Dubhe", "Merak"), ("Merak", "Phecda"), ("Phecda", "Megrez"), ("Megrez", "Dubhe"), ("Megrez", "Alioth"), ("Alioth", "Mizar"), ("Mizar", "Alkaid")],
    "Cassiopeia": [("Caph", "Schedar"), ("Schedar", "Gamma Cas"), ("Gamma Cas", "Ruchbah"), ("Ruchbah", "Segin")],
    "Cygnus": [("Deneb", "Sadr"), ("Sadr", "Albireo"), ("Delta Cyg", "Sadr"), ("Sadr", "Gienah Cyg")],
    "Leo": [("Regulus", "Algieba"), ("Algieba", "Zosma"), ("Zosma", "Denebola"), ("Denebola", "Regulus")],
    "Pegasus": [("Alpheratz", "Scheat"), ("Scheat", "Markab"), ("Markab", "Algenib"), ("Algenib", "Alpheratz")],
    "Scorpius": [("Dschubba", "Antares"), ("Antares", "Sargas"), ("Sargas", "Shaula")],
    "Gemini": [("Castor", "Pollux")],
}


class StarWatchApp(object):
    def __init__(self):
        with open(os.path.join(HERE, _PFX + "config.json"), "r", encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.star_by_name = dict((s[0], s) for s in STARS)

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
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raise kit.Fail("net", "response too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def gather_live(self, city):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        geo_cache = kit.Cache(APP_ID + "-geo", 86400, shape=lambda x: isinstance(x, dict))
        iss_cache = kit.Cache(APP_ID + "-iss", 30, shape=lambda x: isinstance(x, dict))
        ck = city.lower()
        geo = geo_cache.get(ck)
        with cf.ThreadPoolExecutor(max_workers=3) as ex:
            f_geo = None if geo else ex.submit(self.fetch_json, "https://geocoding-api.open-meteo.com/v1/search?name=%s&count=1&language=en" % urllib.parse.quote(city, safe=""), deadline)
            f_iss = ex.submit(self.fetch_json, "https://api.wheretheiss.at/v1/satellites/25544", deadline)
            if f_geo:
                try:
                    geo = f_geo.result()
                    if isinstance(geo, dict) and geo.get("results"):
                        geo_cache.put(ck, geo)
                except Exception:
                    geo = None
            try:
                iss = f_iss.result()
                if isinstance(iss, dict) and "latitude" in iss:
                    iss_cache.put("iss", iss)
            except Exception:
                iss = iss_cache.get("iss")
        place = ((geo or {}).get("results") or [None])[0]
        weather = None
        if place:
            w_url = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
                     "&current=cloud_cover,temperature_2m,visibility&hourly=cloud_cover&forecast_days=1&timezone=auto"
                     % (float(place["latitude"]), float(place["longitude"])))
            w_cache = kit.Cache(APP_ID + "-wx", 180, shape=lambda x: isinstance(x, dict))
            w_ck = "%.2f,%.2f" % (float(place["latitude"]), float(place["longitude"]))
            try:
                weather = self.fetch_json(w_url, deadline)
                if isinstance(weather, dict) and "current" in weather:
                    w_cache.put(w_ck, weather)
            except Exception:
                weather = w_cache.get(w_ck)
        return place, weather, iss

    def jd_and_lst(self, unix_ts, lon_deg):
        jd = unix_ts / 86400.0 + 2440587.5
        d = jd - 2451545.0
        gmst = (18.697374558 + 24.06570982441908 * d) % 24.0
        lst_hours = (gmst + lon_deg / 15.0) % 24.0
        return jd, d, lst_hours

    def ra_dec_to_alt_az(self, ra_h, dec_deg, lat_deg, lst_h):
        ha = math.radians((lst_h - ra_h) * 15.0)
        dec = math.radians(dec_deg)
        lat = math.radians(lat_deg)
        sin_alt = math.sin(dec) * math.sin(lat) + math.cos(dec) * math.cos(lat) * math.cos(ha)
        alt = math.asin(max(-1.0, min(1.0, sin_alt)))
        cos_az = (math.sin(dec) - math.sin(alt) * math.sin(lat)) / (max(1e-6, math.cos(alt) * math.cos(lat)))
        az = math.acos(max(-1.0, min(1.0, cos_az)))
        if math.sin(ha) > 0:
            az = 2 * math.pi - az
        return math.degrees(alt), math.degrees(az)

    def solar_lunar_planets(self, d, lat_deg, lst_h):
        # Mean solar & lunar orbital elements around J2000 (degree-level accuracy for sky dome)
        g_sun = math.radians((357.529 + 0.98560028 * d) % 360.0)
        l_sun = (280.459 + 0.98564736 * d + 1.915 * math.sin(g_sun) + 0.020 * math.sin(2 * g_sun)) % 360.0
        eps = math.radians(23.439 - 0.00000036 * d)
        lsr = math.radians(l_sun)
        sun_ra = (math.degrees(math.atan2(math.cos(eps) * math.sin(lsr), math.cos(lsr))) / 15.0) % 24.0
        sun_dec = math.degrees(math.asin(math.sin(eps) * math.sin(lsr)))
        sun_alt, sun_az = self.ra_dec_to_alt_az(sun_ra, sun_dec, lat_deg, lst_h)

        l_moon = (218.316 + 13.176396 * d) % 360.0
        m_moon = math.radians((134.963 + 13.064993 * d) % 360.0)
        f_moon = math.radians((93.272 + 13.229350 * d) % 360.0)
        lon_m = math.radians((l_moon + 6.289 * math.sin(m_moon)) % 360.0)
        lat_m = math.radians(5.128 * math.sin(f_moon))
        moon_ra = (math.degrees(math.atan2(math.sin(lon_m) * math.cos(eps) - math.tan(lat_m) * math.sin(eps), math.cos(lon_m))) / 15.0) % 24.0
        moon_dec = math.degrees(math.asin(math.sin(lat_m) * math.cos(eps) + math.cos(lat_m) * math.sin(eps) * math.sin(lon_m)))
        moon_alt, moon_az = self.ra_dec_to_alt_az(moon_ra, moon_dec, lat_deg, lst_h)
        elong = (math.degrees(lon_m) - l_sun) % 360.0
        moon_illum = int(round(50.0 * (1.0 - math.cos(math.radians(elong)))))

        # Simplified heliocentric circular/low-eccentricity positions for visible outer/inner planets
        earth_l = math.radians((100.464 + 0.985609 * d) % 360.0)
        earth_x, earth_y = math.cos(earth_l), math.sin(earth_l)
        planet_defs = [
            ("Venus", 0.723, 181.98, 1.602130, (255, 245, 195)),
            ("Mars", 1.524, 355.45, 0.524021, (255, 128, 92)),
            ("Jupiter", 5.203, 34.40, 0.083085, (255, 224, 165)),
            ("Saturn", 9.537, 49.94, 0.033444, (230, 212, 155)),
        ]
        planets = []
        for pname, r, l0, rate, col in planet_defs:
            pl = math.radians((l0 + rate * d) % 360.0)
            dx = r * math.cos(pl) - earth_x
            dy = r * math.sin(pl) - earth_y
            ecl_lon = math.atan2(dy, dx)
            pra = (math.degrees(math.atan2(math.cos(eps) * math.sin(ecl_lon), math.cos(ecl_lon))) / 15.0) % 24.0
            pdec = math.degrees(math.asin(max(-1.0, min(1.0, math.sin(eps) * math.sin(ecl_lon)))))
            palt, paz = self.ra_dec_to_alt_az(pra, pdec, lat_deg, lst_h)
            planets.append({"name": pname, "alt": palt, "az": paz, "color": col})
        return {"alt": sun_alt, "az": sun_az}, {"alt": moon_alt, "az": moon_az, "illum": moon_illum, "phase_deg": elong}, planets

    def make_png(self, width, height, buf):
        raw = bytearray()
        stride = width * 3
        for y in range(height):
            raw.append(0)
            row_start = y * stride
            raw.extend(buf[row_start: row_start + stride])

        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")

    def canvas_helpers(self, W, H):
        buf = bytearray(W * H * 3)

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
            r2 = r * r
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r2:
                        put(int(round(cx)) + dx, int(round(cy)) + dy, rgb)

        def text(x0, y0, s, rgb, scale=1):
            cx = x0
            for ch in str(s).upper():
                g = FONT_3X5.get(ch)
                if g:
                    for ry, row in enumerate(g):
                        for rx, bit in enumerate(row):
                            if bit == "1":
                                for sy in range(scale):
                                    for sx in range(scale):
                                        put(cx + rx * scale + sx, y0 + ry * scale + sy, rgb)
                cx += 4 * scale

        return buf, put, line, circle, disc, text

    def project(self, alt_deg, az_deg, cx, cy, radius):
        r = radius * (90.0 - alt_deg) / 90.0
        a = math.radians(az_deg)
        # Standard sky chart orientation: North up, East left (looking up!)
        return cx - r * math.sin(a), cy - r * math.cos(a)

    def render_sky_png(self, city_label, lat, lst_h, sun, moon, planets, iss_info, highlight_const=None, zoom_moon=False):
        W, H = 440, 220
        buf, put, line, circle, disc, text = self.canvas_helpers(W, H)
        cx, cy, R = 128, 110, 94
        # Background night sky dome
        for y in range(H):
            row_off = y * W * 3
            dy = y - cy
            for x in range(W):
                dx = x - cx
                dist2 = dx * dx + dy * dy
                idx = row_off + x * 3
                if dist2 <= R * R:
                    f = math.sqrt(dist2) / R
                    buf[idx] = int(6 + 10 * f)
                    buf[idx + 1] = int(12 + 20 * f)
                    buf[idx + 2] = int(32 + 34 * f)
                else:
                    buf[idx], buf[idx + 1], buf[idx + 2] = 6, 9, 18

        circle(cx, cy, R, (72, 112, 168))
        circle(cx, cy, int(R * 0.66), (26, 46, 82))
        circle(cx, cy, int(R * 0.33), (26, 46, 82))
        for i in range(-R, R + 1, 6):
            put(cx + i, cy, (30, 52, 88))
            put(cx, cy + i, (30, 52, 88))
        text(cx - 2, cy - R - 9, "N", (180, 215, 255))
        text(cx - 2, cy + R + 4, "S", (180, 215, 255))
        text(cx - R - 8, cy - 2, "E", (180, 215, 255))
        text(cx + R + 4, cy - 2, "W", (180, 215, 255))

        star_xy = {}
        for name, ra, dec, mag, col in STARS:
            alt, az = self.ra_dec_to_alt_az(ra, dec, lat, lst_h)
            if alt >= 0:
                sx, sy = self.project(alt, az, cx, cy, R)
                star_xy[name] = (sx, sy, mag, col)

        for cname, segs in CONSTELLATIONS.items():
            is_hi = highlight_const == cname
            lcol = (245, 198, 86) if is_hi else (42, 72, 122)
            for a, b in segs:
                if a in star_xy and b in star_xy:
                    line(star_xy[a][0], star_xy[a][1], star_xy[b][0], star_xy[b][1], lcol)

        for name, (sx, sy, mag, col) in star_xy.items():
            rad = 2 if mag < 0.7 else (1 if mag < 2.2 else 0)
            if highlight_const and any(name in seg for seg in CONSTELLATIONS.get(highlight_const, ())):
                disc(sx, sy, max(1, rad), (255, 232, 150))
            elif rad == 0:
                put(int(round(sx)), int(round(sy)), col)
            else:
                disc(sx, sy, rad, col)

        for p in planets:
            if p["alt"] >= 0:
                px, py = self.project(p["alt"], p["az"], cx, cy, R)
                disc(px, py, 2, p["color"])
                circle(int(round(px)), int(round(py)), 4, p["color"])
                text(int(round(px)) + 6, int(round(py)) - 2, p["name"][:3], p["color"])

        if moon["alt"] >= 0:
            mx, my = self.project(moon["alt"], moon["az"], cx, cy, R)
            disc(mx, my, 4, (245, 240, 200))
            circle(int(round(mx)), int(round(my)), 6, (255, 210, 110))
            text(int(round(mx)) + 8, int(round(my)) - 2, "MOON", (255, 230, 140))

        # Right telemetry sidebar panel inside canvas
        sx0 = 244
        text(sx0, 12, city_label[:16], (235, 242, 255), scale=2)
        text(sx0, 30, "LST %02d:%02d" % (int(lst_h), int((lst_h % 1) * 60)), (135, 180, 235))
        text(sx0, 42, "SUN %+.0f" % sun["alt"], (255, 195, 120))
        text(sx0, 54, "MOON %d%%" % moon["illum"], (245, 238, 185))
        if highlight_const:
            text(sx0, 70, highlight_const[:15], (255, 210, 96))
        else:
            text(sx0, 70, "STARS %d UP" % len(star_xy), (175, 210, 255))

        # Draw Moon phase mini-disc on sidebar when zoom_moon or overview
        mr, mcx, mcy = 15 if zoom_moon else 12, sx0 + 26, 110
        for dy in range(-mr, mr + 1):
            for dx in range(-mr, mr + 1):
                if dx * dx + dy * dy <= mr * mr:
                    lit = dx >= 0 if moon["phase_deg"] < 180 else dx <= 0
                    frac = abs(moon["illum"] - 50) / 50.0
                    edge = int(round(mr * frac))
                    if moon["illum"] >= 50:
                        on = lit or abs(dx) <= edge
                    else:
                        on = lit and abs(dx) >= edge
                    put(mcx + dx, mcy + dy, (245, 236, 188) if on else (28, 36, 56))
        circle(mcx, mcy, mr, (120, 140, 180))

        if iss_info:
            text(sx0, 144, "ISS %s KM" % int(round(float(iss_info.get("altitude", 420)))), (110, 235, 190))
            text(sx0, 156, "VEL %d KPH" % int(round(float(iss_info.get("velocity", 27600)))), (110, 235, 190))

        text(sx0, 204, "ALT/AZ SKY DOME", (95, 125, 165))
        return self.make_png(W, H, buf)

    def render_seeing_png(self, city_label, cloud_vals, cur_cloud, temp_c):
        W, H = 440, 220
        buf, put, line, circle, disc, text = self.canvas_helpers(W, H)
        for i in range(W * H):
            buf[i * 3], buf[i * 3 + 1], buf[i * 3 + 2] = 7, 11, 24
        text(18, 12, "%s CLOUD SEEING" % city_label[:14], (220, 235, 255), scale=2)
        text(18, 32, "NOW %d%% CLOUD  %.1f C" % (int(cur_cloud), float(temp_c)), (120, 220, 180))
        vals = (cloud_vals or [20] * 12)[:16]
        bx0, by0, bw, bh = 22, 186, 19, 112
        line(bx0 - 4, by0, bx0 + len(vals) * (bw + 5), by0, (80, 110, 155))
        for i, v in enumerate(vals):
            v = max(0, min(100, int(v)))
            h = max(3, int(bh * v / 100.0))
            col = (85, 215, 155) if v < 25 else ((240, 195, 85) if v < 60 else (225, 105, 95))
            x = bx0 + i * (bw + 5)
            for yy in range(by0 - h, by0):
                for xx in range(x, x + bw):
                    put(xx, yy, col)
        text(18, 198, "LOWER BAR = CLEARER DARK SKY", (145, 175, 215))
        return self.make_png(W, H, buf)

    def hero_wrap(self, png_bytes, alt, caption, credit):
        try:
            fields = kit.hero_fields(png_bytes)
            fields["hero_alt"] = alt
            fields["hero_caption"] = caption
            fields["hero_credit"] = credit
            return fields
        except kit.KitError:
            return {}

    def build_rows(self, city_label, lat, lon, tz, now_ts, weather, iss, hint_note):
        jd, d, lst_h = self.jd_and_lst(now_ts, lon)
        sun, moon, planets = self.solar_lunar_planets(d, lat, lst_h)
        vis_stars = [(n, self.ra_dec_to_alt_az(ra, dec, lat, lst_h)) for n, ra, dec, _, _ in STARS]
        vis_stars = [(n, alt, az) for n, (alt, az) in vis_stars if alt >= 5.0]
        cur = (weather or {}).get("current") or {}
        cloud = cur.get("cloud_cover", 25)
        temp_c = cur.get("temperature_2m", 12.0)
        vis_m = cur.get("visibility", 20000)
        dark = "Dark sky" if sun["alt"] < -12 else ("Twilight" if sun["alt"] < 0 else "Daylight")
        seeing = "Clear" if cloud < 25 else ("Partly cloudy" if cloud < 60 else "Overcast")

        rows = []
        # Row 1: All-sky planisphere hero
        sky_png = self.render_sky_png(city_label, lat, lst_h, sun, moon, planets, iss)
        vis_plist = [p for p in planets if p["alt"] > 0]
        p_txt = ", ".join("%s (%+.0f deg)" % (p["name"], p["alt"]) for p in vis_plist) or "None above horizon"
        rows.append(kit.safe_row(
            "All-Sky Planisphere - %s" % city_label,
            "%s - %d%% cloud (%s) - %d bright stars up" % (dark, int(cloud), seeing, len(vis_stars)),
            icon="Globe",
            badge=seeing.upper(),
            open_url="https://stellarium-web.org/",
            copy_raw="%s %.2f,%.2f LST %02d:%02d" % (city_label, lat, lon, int(lst_h), int((lst_h % 1) * 60)),
            body="Coordinates: **%.2f, %.2f** (%s)\nLocal Sidereal Time: **%02d:%02d** | Sun alt: **%+.1f deg (%s)**\nMoon: **%d%% lit** (alt %+.0f deg) | Visible planets: **%s**\n\n%s"
                 % (lat, lon, tz or "UTC", int(lst_h), int((lst_h % 1) * 60), sun["alt"], dark, moon["illum"], moon["alt"], p_txt, hint_note),
            **self.hero_wrap(sky_png, "All-sky star chart for %s" % city_label, "%s | %s (%d%% cloud)" % (city_label, dark, int(cloud)), "Pure-Python ephemeris + Open-Meteo + WhereTheISS"),
        ))

        # Row 2: Moon & Planets
        moon_png = self.render_sky_png(city_label, lat, lst_h, sun, moon, planets, iss, zoom_moon=True)
        rows.append(kit.safe_row(
            "Moon (%d%%) & Visible Planets" % moon["illum"],
            "%d planets above horizon right now" % len(vis_plist),
            icon="Sparkles",
            badge="%d%% LIT" % moon["illum"],
            open_url="https://moon.nasa.gov/",
            body="\n".join(["Moon altitude: **%+.1f deg** (azimuth **%d deg**)" % (moon["alt"], int(moon["az"]))] +
                           ["- **%s**: altitude %+.1f deg, azimuth %d deg" % (p["name"], p["alt"], int(p["az"])) for p in planets]),
            **self.hero_wrap(moon_png, "Moon and planets for %s" % city_label, "Moon %d%% illuminated" % moon["illum"], "J2000 planetary ephemeris"),
        ))

        # Top 3 visible constellations highlighted in gold
        const_scores = []
        for cname, segs in CONSTELLATIONS.items():
            names = set(x for a, b in segs for x in (a, b))
            alts = [self.ra_dec_to_alt_az(self.star_by_name[n][1], self.star_by_name[n][2], lat, lst_h)[0] for n in names if n in self.star_by_name]
            up = [a for a in alts if a > 5.0]
            if len(up) >= 2:
                const_scores.append((sum(up) / len(up), cname, len(up), len(alts)))
        const_scores.sort(reverse=True)
        for avg_alt, cname, up_n, tot_n in const_scores[:3]:
            c_png = self.render_sky_png(city_label, lat, lst_h, sun, moon, planets, iss, highlight_const=cname)
            rows.append(kit.safe_row(
                "Constellation: %s" % cname,
                "%d of %d stars above 5 deg - mean alt %d deg" % (up_n, tot_n, int(avg_alt)),
                icon="Sparkles",
                badge="%d DEG" % int(avg_alt),
                open_url="",
                body="**%s** is highlighted in gold on the planisphere above (%d/%d key stars above 5 deg, mean altitude %d deg)." % (cname, up_n, tot_n, int(avg_alt)),
                **self.hero_wrap(c_png, "%s highlighted in sky chart" % cname, "%s over %s" % (cname, city_label), "Visible constellation highlight"),
            ))

        # Seeing & Hourly cloud forecast PNG
        hourly = ((weather or {}).get("hourly") or {}).get("cloud_cover") or [cloud] * 10
        see_png = self.render_seeing_png(city_label, hourly, cloud, temp_c)
        rows.append(kit.safe_row(
            "Cloud Cover & Seeing Forecast",
            "Current cloud %d%% - temp %.1f C - vis %.1f km" % (int(cloud), float(temp_c), float(vis_m) / 1000.0),
            icon="CloudSun",
            badge="%d%% CLD" % int(cloud),
            open_url="https://open-meteo.com/",
            body="Current sky cover: **%d%% (%s)** | Visibility: **%.1f km** | Temp: **%.1f C**\n\nHourly bars show forecast cloud percentage (shorter green bars = better dark-sky transparency)." % (int(cloud), seeing, float(vis_m) / 1000.0, float(temp_c)),
            **self.hero_wrap(see_png, "Cloud seeing chart for %s" % city_label, "Open-Meteo hourly cloud forecast", "api.open-meteo.com"),
        ))

        if iss:
            ilat, ilon = float(iss.get("latitude", 0)), float(iss.get("longitude", 0))
            ialt, ivel = float(iss.get("altitude", 420)), float(iss.get("velocity", 27600))
            dist_km = 6371.0 * math.acos(max(-1.0, min(1.0, math.sin(math.radians(lat)) * math.sin(math.radians(ilat)) + math.cos(math.radians(lat)) * math.cos(math.radians(ilat)) * math.cos(math.radians(lon - ilon)))))
            rows.append(kit.safe_row(
                "ISS Live Orbit",
                "Alt %.0f km - %.0f km/h - %.0f km away" % (ialt, ivel, dist_km),
                icon="Navigation",
                badge=str(iss.get("visibility", "ORBIT")).upper()[:10],
                open_url="https://isstracker.pl/",
                body="Sub-satellite point: **%.2f, %.2f**\nAltitude: **%.1f km** | Velocity: **%.0f km/h**\nGreat-circle range from %s: **%.0f km**" % (ilat, ilon, ialt, ivel, city_label, dist_km),
                **self.hero_wrap(sky_png, "ISS telemetry", "ISS %.0f km from %s" % (dist_km, city_label), "api.wheretheiss.at"),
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
            'placeholder_examples: ["Tokyo", "London", "San Francisco", "demo"]',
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
        city = self.cfg["default_city"] if not query or query == "demo" else query
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or query == "demo":
            fx = self.load_fixtures()
            place = fx["geo"]["results"][0]
            rows = self.build_rows(
                "%s, %s" % (place["name"], place["country"]),
                float(place["latitude"]), float(place["longitude"]),
                place.get("timezone", "Asia/Tokyo"),
                float(fx["_now"]), fx["weather"], fx["iss"],
                "Sample sky chart shown (`demo`). Type any city name for live sky + weather.",
            )
            kit.emit(rows)
        place, weather, iss = self.gather_live(city)
        if not place:
            kit.emit([kit.row("City not found", 'No geocoding match for "%s". Try San Francisco, Tokyo, or demo.' % city, icon="Search", copy=False)])
        label = "%s, %s" % (place["name"], place.get("country", ""))
        kit.emit(self.build_rows(
            label.strip(", "),
            float(place["latitude"]), float(place["longitude"]),
            place.get("timezone", "UTC"),
            time.time(), weather, iss,
            "Type any city (e.g. `=star-watch London` or `=star-watch Reykjavik`) to re-project the sky dome.",
        ))


if __name__ == "__main__":
    kit.run_guarded(StarWatchApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
