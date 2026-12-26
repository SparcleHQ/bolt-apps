#!/usr/bin/env python3
"""=cloudflare: Read-only Cloudflare edge cockpit for Boltex. STRICTLY GET-only.

Views:    overview | zones | dns | ssl | workers
Filter:   =cloudflare <view> <substring>
Key:      BOLT_VAULT_CLOUDFLARE_API_TOKEN (Boltex Vault) -> CLOUDFLARE_API_TOKEN -> ~/.config/bolt-cloudflare/.env
Demo:     BOLT_SETTING_DEMO_MODE=true, BOLT_APP_FIXTURE=1, BOLT_CLOUDFLARE_FIXTURE=<path>, or no token.
"""
import collections
import hashlib
import http.client
import json
import math
import os
import re
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BASE = "https://api.cloudflare.com"
DASH_URL = "https://dash.cloudflare.com"
ENV_FILE = os.path.expanduser("~/.config/bolt-cloudflare/.env")
FIXTURE_FILE = os.path.join(HERE, "cloudflare__fixtures.json")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}\Z")
MAX_BYTES = 4 * 1024 * 1024
VIEWS = ("overview", "zones", "dns", "ssl", "workers")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def truthy(val):
    return str(val or "").strip().lower() in ("1", "true", "yes", "on")


def emit(rows):
    print(json.dumps(rows))
    sys.exit(0)


def short(s, n=64):
    t = " ".join(str(s or "").split())
    return t if len(t) <= n else t[: n - 1] + "..."


def _read_owner_only_file(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            return None
        if os.name != "nt" and info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            return None
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            fd = -1
            return f.read()
    finally:
        if fd >= 0:
            os.close(fd)


def find_key():
    k = (os.environ.get("BOLT_VAULT_CLOUDFLARE_API_TOKEN") or os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if k:
        return k
    try:
        text = _read_owner_only_file(ENV_FILE)
        if text:
            for line in text.splitlines():
                line = line.strip()
                if line.startswith("CLOUDFLARE_API_TOKEN="):
                    return line.split("=", 1)[1].strip().strip("'\"")
    except (OSError, ValueError):
        pass
    return ""


def cache_ttl():
    raw = os.environ.get("BOLT_SETTING_CACHE_TTL")
    if raw is None or str(raw).strip() == "":
        return 45
    try:
        fv = float(str(raw).strip())
        if not math.isfinite(fv):
            return 45
        return max(0, min(3600, int(fv)))
    except (ValueError, OverflowError):
        return 45


def _verified_cache_dir():
    state_dir = (os.environ.get("BOLT_APP_DATA_DIR") or "").strip()
    if not state_dir:
        xdg = (os.environ.get("XDG_CACHE_HOME") or os.environ.get("LOCALAPPDATA") or "").strip()
        base_dir = xdg if xdg else os.path.expanduser("~/.cache")
        state_dir = os.path.join(base_dir, "bolt-cloudflare")
    drive, rest = os.path.splitdrive(state_dir)
    stripped = rest.rstrip("/\\")
    state_dir = drive + (stripped if stripped else rest[:1])
    dir_fd = -1
    try:
        if os.path.islink(state_dir):
            return ""
        os.makedirs(state_dir, mode=0o700, exist_ok=True)
        if os.name == "nt":
            return state_dir if os.path.isdir(state_dir) and not os.path.islink(state_dir) else ""
        dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        dir_fd = os.open(state_dir, dir_flags)
        info = os.fstat(dir_fd)
        if not stat.S_ISDIR(info.st_mode):
            return ""
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            return ""
        if info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            if hasattr(os, "fchmod"):
                os.fchmod(dir_fd, 0o700)
            else:
                os.chmod(state_dir, 0o700)
        return state_dir
    except OSError:
        return ""
    finally:
        if dir_fd >= 0:
            os.close(dir_fd)


def cache_path(base, key, zfilter):
    d = _verified_cache_dir()
    if not d:
        return ""
    digest = hashlib.sha256(json.dumps([base, key, zfilter], separators=(",", ":")).encode("utf-8")).hexdigest()[:24]
    return os.path.join(d, "cloudflare-cache-%s.json" % digest)


def read_cache(path, ttl):
    if not path or ttl <= 0:
        return None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = -1
    try:
        fd = os.open(path, flags)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            return None
        if os.name != "nt" and info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            return None
        if time.time() - info.st_mtime > ttl:
            return None
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            fd = -1
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None
    finally:
        if fd >= 0:
            os.close(fd)


def write_cache(path, data):
    if not path:
        return
    cache_dir = os.path.dirname(path)
    tmp = ""
    fd = -1
    try:
        fd, tmp = tempfile.mkstemp(prefix=".cf-cache-", suffix=".tmp", dir=cache_dir)
        if os.name != "nt":
            os.fchmod(fd, 0o600) if hasattr(os, "fchmod") else os.chmod(tmp, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            fd = -1
            json.dump(data, f)
        os.replace(tmp, path)
        tmp = ""
    except OSError:
        pass
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def normalize_data(d):
    src = d if isinstance(d, dict) else {}
    return {
        "zones": [x for x in (src.get("zones") if isinstance(src.get("zones"), list) else []) if isinstance(x, dict)],
        "ssl": [x for x in (src.get("ssl") if isinstance(src.get("ssl"), list) else []) if isinstance(x, dict)],
        "dns": [x for x in (src.get("dns") if isinstance(src.get("dns"), list) else []) if isinstance(x, dict)],
        "workers": [x for x in (src.get("workers") if isinstance(src.get("workers"), list) else []) if isinstance(x, dict)],
    }


def _read_bounded_file(path, limit=MAX_BYTES):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("fixture path is not a regular file")
        with os.fdopen(fd, "rb") as f:
            fd = -1
            raw = f.read(limit + 1)
    finally:
        if fd >= 0:
            os.close(fd)
    if len(raw) > limit:
        raise ValueError("fixture file too large")
    return raw.decode("utf-8")


def load_fixture():
    custom = (os.environ.get("BOLT_CLOUDFLARE_FIXTURE") or "").strip()
    path = custom if custom else FIXTURE_FILE
    try:
        return normalize_data(json.loads(_read_bounded_file(path)))
    except (OSError, ValueError):
        emit(error_rows(
            "Could not load fixture file",
            "Invalid or unreadable JSON",
            "Check BOLT_CLOUDFLARE_FIXTURE or reinstall =cloudflare.",
        ))


def _validate_api_base(base, expected_host):
    raw = str(base or "")
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in raw):
        raise ValueError("invalid API base URL")
    try:
        u = urllib.parse.urlparse(raw)
        port = u.port
    except ValueError:
        raise ValueError("invalid API base URL")
    if (
        u.scheme != "https"
        or (u.hostname or "").lower() != expected_host
        or u.username is not None
        or u.password is not None
        or "@" in (u.netloc or "")
        or port not in (None, 443)
        or u.path not in ("", "/")
        or u.params
        or u.query
        or u.fragment
    ):
        raise ValueError("refusing to send Cloudflare token to unexpected host")
    return "https://" + expected_host


def http_get(base, key, path):
    clean_base = _validate_api_base(base, "api.cloudflare.com")
    req = urllib.request.Request(
        clean_base + path,
        method="GET",
        headers={
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
            "User-Agent": "Boltex-Cloudflare/1.0",
        },
    )
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(req, timeout=10) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("response too large")
    body = json.loads(raw.decode("utf-8", "replace") or "null")
    if isinstance(body, dict) and body.get("success") is False:
        raise ValueError("cloudflare api returned failure")
    return body.get("result") if isinstance(body, dict) else []


def error_rows(title, subtitle, msg):
    return [
        {"title": title, "subtitle": subtitle, "open_url": DASH_URL, "copy_text": "%s: %s" % (title, subtitle)},
        {"title": "Status", "set": "tiles", "kpi_visual": "number", "kpi_label": "Status", "kpi_value": 0, "kpi_note": short(msg, 48), "kpi_badge": "ACTION"},
        {"title": "Cloudflare API", "set": "zone_tbl", "name": "Cloudflare API", "ssl": "-", "plan": short(subtitle, 24), "state": "error"},
        {"title": "Setup required", "set": "alerts", "tone": "error", "action": msg, "area": "Setup"},
        {"title": "Status", "set": "dns_chart", "label": "Status", "value": 0},
    ]


def load():
    fx_env = os.environ.get("BOLT_APP_FIXTURE")
    custom_fx = (os.environ.get("BOLT_CLOUDFLARE_FIXTURE") or "").strip()
    if custom_fx or truthy(os.environ.get("BOLT_SETTING_DEMO_MODE")) or truthy(fx_env):
        return load_fixture(), True, "Demo mode (synthetic sample data)", [], []

    key = find_key()
    if not key:
        if fx_env == "0":
            emit(error_rows(
                "Add your Cloudflare API token",
                "Open =cloudflare Settings -> Cloudflare API Token",
                "Create a scoped read-only API token in Cloudflare and save it in Boltex Vault.",
            ))
        return load_fixture(), True, "Sample preview (add read-only token in Settings)", [], []

    zfilter = (os.environ.get("BOLT_SETTING_ZONE_FILTER") or "").strip().lower()
    ttl = cache_ttl()
    cpath = cache_path(DEFAULT_BASE, key, zfilter)
    cached = read_cache(cpath, ttl)
    if cached is not None:
        if isinstance(cached.get("data"), dict):
            raw_notes = cached.get("notes")
            cached_notes = [str(x) for x in raw_notes if isinstance(x, str)] if isinstance(raw_notes, list) else []
            return normalize_data(cached["data"]), False, "Live (cached)", [], cached_notes
        return normalize_data(cached), False, "Live (cached)", [], []

    auth_err = []
    try:
        zones = http_get(DEFAULT_BASE, key, "/client/v4/zones?per_page=25") or []
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            auth_err.append(e.code)
        emit(error_rows(
            "Cloudflare rejected the token" if auth_err else "Could not reach Cloudflare",
            "HTTP %d" % e.code,
            "Verify your scoped read-only Cloudflare API token in =cloudflare Settings." if auth_err else ("Rate limited by Cloudflare. Wait a moment and retry." if e.code == 429 else "Cloudflare returned an unexpected error. Try again shortly."),
        ))
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        emit(error_rows(
            "Could not reach Cloudflare",
            "Network error",
            "Check your internet connection, then run =cloudflare again.",
        ))

    if not isinstance(zones, list):
        zones = []
    notes = []
    matching = [z for z in zones if isinstance(z, dict) and (not zfilter or zfilter in str(z.get("name") or "").lower())]
    selected = matching[:5]
    if len(matching) > 5:
        notes.append("Showing DNS/SSL details for first 5 of %d zones (set Zone Filter to narrow)" % len(matching))
    failed = []
    ssl_rows = []
    dns_rows = []
    workers = []

    def load_zone(z):
        zid = str(z.get("id") or "")
        zname = str(z.get("name") or "zone")
        if not ID_RE.match(zid):
            return None, [], True
        ssl_item = None
        dns_items = []
        ok = True
        try:
            s = http_get(DEFAULT_BASE, key, "/client/v4/zones/%s/settings/ssl" % zid)
            if isinstance(s, dict):
                ssl_item = {"zone": zname, "mode": str(s.get("value") or "unknown"), "status": str(z.get("status") or "active")}
        except (urllib.error.HTTPError, urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            ok = False
        try:
            recs = http_get(DEFAULT_BASE, key, "/client/v4/zones/%s/dns_records?per_page=50" % zid)
            if isinstance(recs, list):
                for r in recs:
                    if isinstance(r, dict):
                        row = dict(r)
                        row["zone"] = zname
                        dns_items.append(row)
        except (urllib.error.HTTPError, urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            ok = False
        return ssl_item, dns_items, ok

    with ThreadPoolExecutor(max_workers=4) as ex:
        for s_item, d_items, ok in ex.map(load_zone, selected):
            if s_item:
                ssl_rows.append(s_item)
            dns_rows.extend(d_items)
            if not ok:
                failed.append("zone_details")

    try:
        accts = http_get(DEFAULT_BASE, key, "/client/v4/accounts?per_page=5") or []
        if isinstance(accts, list) and len(accts) > 1:
            notes.append("Showing Workers for first account only (%d accounts found)" % len(accts))
        if isinstance(accts, list) and accts and isinstance(accts[0], dict):
            aid = str(accts[0].get("id") or "")
            if ID_RE.match(aid):
                ws = http_get(DEFAULT_BASE, key, "/client/v4/accounts/%s/workers/scripts" % aid) or []
                if isinstance(ws, list):
                    workers = [w for w in ws if isinstance(w, dict)]
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            notes.append("Workers scope not granted on token (optional)")
        else:
            failed.append("workers")
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        failed.append("workers")

    data = normalize_data({
        "zones": zones,
        "ssl": ssl_rows,
        "dns": dns_rows,
        "workers": workers,
    })
    failed_unique = sorted(set(failed))
    if not failed_unique:
        write_cache(cpath, {"data": data, "notes": notes})
    return data, False, "Live" if not failed_unique else "Live (partial)", failed_unique, notes


def make_row(title, subtitle, open_url=None, copy_text=None, nav_view=None, nav_label=None, **extra):
    url = open_url or DASH_URL
    row = {
        "title": title,
        "subtitle": subtitle,
        "open_url": url,
        "copy_text": copy_text if copy_text is not None else "%s: %s" % (title, subtitle),
    }
    if nav_view:
        row["nav"] = {"view": nav_view}
    row.update(extra)
    return row


def ssl_tone(mode):
    m = str(mode or "").lower()
    if m in ("strict", "full_strict"):
        return "ok"
    if m == "full":
        return "warn"
    return "error"


def overview(d, is_demo, mode_label, failed, notes=None, query=""):
    zones, ssl_rows, dns, workers = d["zones"], d["ssl"], d["dns"], d["workers"]
    active_z = sum(1 for z in zones if str(z.get("status") or "").lower() == "active")
    strict_ssl = sum(1 for s in ssl_rows if str(s.get("mode") or "").lower() in ("strict", "full_strict"))
    proxied = sum(1 for r in dns if r.get("proxied") is True)
    ssl_by_zone = {str(s.get("zone") or ""): str(s.get("mode") or "-") for s in ssl_rows}

    badge = "SAMPLE" if is_demo else "LIVE"
    list_rows = [
        make_row("Cloudflare · %s" % mode_label, "%d active zones · %d DNS records" % (active_z, len(dns)), open_url=DASH_URL),
        make_row("Zones · %d" % len(zones), "%d active" % active_z, nav_view="zones", nav_label="Zones"),
        make_row("DNS Records · %d" % len(dns), "%d proxied through edge" % proxied, nav_view="dns", nav_label="DNS"),
        make_row("SSL/TLS · %d" % len(ssl_rows), "%d strict mode" % strict_ssl, nav_view="ssl", nav_label="SSL"),
        make_row("Workers · %d" % len(workers), "Deployed edge scripts", nav_view="workers", nav_label="Workers"),
    ]
    if query:
        q = query.lower()
        filt = [r for r in list_rows if q in r["title"].lower() or q in r["subtitle"].lower()]
        if filt:
            list_rows = filt

    tiles = [
        {"title": "Active Zones", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Active Zones", "kpi_value": active_z, "kpi_max": max(1, len(zones)), "kpi_note": "%d total" % len(zones), "kpi_badge": badge},
        {"title": "Strict SSL", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Strict SSL", "kpi_value": strict_ssl, "kpi_max": max(1, len(ssl_rows)), "kpi_note": "%d checked" % len(ssl_rows), "kpi_badge": "OK" if (ssl_rows and strict_ssl == len(ssl_rows)) else ("REVIEW" if ssl_rows else "UNKNOWN")},
        {"title": "DNS Records", "set": "tiles", "kpi_visual": "number", "kpi_label": "DNS Records", "kpi_value": len(dns), "kpi_note": "%d proxied" % proxied, "kpi_badge": "OK"},
        {"title": "Workers", "set": "tiles", "kpi_visual": "number", "kpi_label": "Workers", "kpi_value": len(workers), "kpi_note": "Edge scripts", "kpi_badge": "LIVE"},
    ]
    zone_tbl = [
        {
            "title": str(z.get("name") or "zone"),
            "set": "zone_tbl",
            "name": str(z.get("name") or "zone"),
            "ssl": ssl_by_zone.get(str(z.get("name") or ""), "-"),
            "plan": str(((z.get("plan") or {}).get("name") if isinstance(z.get("plan"), dict) else "") or "Free"),
            "state": "ok" if str(z.get("status") or "").lower() == "active" else "warn",
        }
        for z in zones
    ]
    alerts = []
    if failed:
        alerts.append({"title": "Partial data", "set": "alerts", "tone": "warn", "action": "Failed endpoints: %s (retry or check read scopes)" % ", ".join(failed), "area": "API"})
    for note in notes or []:
        alerts.append({"title": "Scope cap", "set": "alerts", "tone": "neutral", "action": note, "area": "Scope"})
    inactive_zones = [str(z.get("name") or "zone") for z in zones if str(z.get("status") or "").lower() != "active"]
    if inactive_zones:
        alerts.append({"title": "Zone status", "set": "alerts", "tone": "warn", "action": "Inactive zone(s): %s" % ", ".join(inactive_zones[:3]), "area": "Zones"})
    weak_ssl = [str(s.get("zone") or "zone") for s in ssl_rows if ssl_tone(s.get("mode")) != "ok"]
    if weak_ssl:
        alerts.append({"title": "SSL posture", "set": "alerts", "tone": "warn", "action": "Consider Full (strict) SSL on: %s" % ", ".join(weak_ssl[:3]), "area": "SSL"})
    if not alerts:
        if not zones or not ssl_rows:
            alerts.append({"title": "No zones", "set": "alerts", "tone": "neutral", "action": "No zones loaded yet (check zone filter or token scopes)", "area": "Edge"})
        else:
            alerts.append({"title": "Edge healthy", "set": "alerts", "tone": "ok", "action": "All zones active with strict SSL posture", "area": "Edge"})
    rc = collections.Counter(str(r.get("type") or "?").upper() for r in dns)
    chart = [{"title": k, "set": "dns_chart", "label": k, "value": v} for k, v in rc.most_common()]
    if not chart:
        chart = [{"title": "None", "set": "dns_chart", "label": "Records", "value": 0}]
    return list_rows + tiles + zone_tbl + alerts + chart


def list_detail(view, items, row_fn, tiles, query=""):
    rows = [make_row("Back to overview", "%s · %d items" % (view.title(), len(items)), nav_view="overview", nav_label="Overview")]
    tbl = []
    q = query.lower().strip()
    idx = 0
    for item in items:
        r, t = row_fn(item)
        hay = (r["title"] + " " + r["subtitle"] + " " + str(r.get("copy_text") or "") + " " + " ".join(str(v) for v in t.values())).lower()
        if q and q not in hay:
            continue
        rid = "item-%s-%d" % (view, idx)
        idx += 1
        r["id"] = rid
        t["id"] = rid
        t["set"] = "rows_tbl"
        rows.append(r)
        tbl.append(t)
    if not tbl:
        msg = "No matching %s" % view if q else "No %s found" % view
        rows.append(make_row(msg, "Clear filter or check token read scopes", open_url=DASH_URL))
        tbl.append({"title": msg, "name": msg, "state": "neutral", "set": "rows_tbl"})
    return rows + tiles + tbl


def view_zones(d, q):
    items = d["zones"]
    act = sum(1 for z in items if str(z.get("status") or "").lower() == "active")
    tiles = [{"title": "Active", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Active Zones", "kpi_value": act, "kpi_max": max(1, len(items)), "kpi_note": "%d total" % len(items), "kpi_badge": "OK"}]

    def one(z):
        zn = str(z.get("name") or "zone")
        plan = str(((z.get("plan") or {}).get("name") if isinstance(z.get("plan"), dict) else "") or "Free")
        st = str(z.get("status") or "unknown").lower()
        tone = "ok" if st == "active" else "warn"
        r = make_row(zn, "%s · %s" % (plan, st), open_url=DASH_URL)
        t = {"title": zn, "name": zn, "plan": plan, "state": tone}
        return r, t

    return list_detail("zones", items, one, tiles, q)


def view_dns(d, q):
    items = d["dns"]
    prox = sum(1 for r in items if r.get("proxied") is True)
    tiles = [
        {"title": "Records", "set": "tiles", "kpi_visual": "number", "kpi_label": "Records", "kpi_value": len(items), "kpi_note": "Across loaded zones", "kpi_badge": "LIVE"},
        {"title": "Proxied", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Proxied", "kpi_value": prox, "kpi_max": max(1, len(items)), "kpi_note": "Orange cloud", "kpi_badge": "OK"},
    ]

    def one(rec):
        rn = str(rec.get("name") or "-")
        rt = str(rec.get("type") or "-").upper()
        content = short(rec.get("content") or "-", 40)
        proxied = rec.get("proxied") is True
        tone = "ok" if proxied else "neutral"
        r = make_row("%s  %s" % (rt, rn), "%s · %s" % (content, "proxied" if proxied else "DNS only"), open_url=DASH_URL, copy_text="%s %s %s" % (rt, rn, rec.get("content") or ""))
        t = {"title": rn, "name": rn, "rtype": rt, "content": content, "state": tone}
        return r, t

    return list_detail("dns", items, one, tiles, q)


def view_ssl(d, q):
    items = d["ssl"]
    strict_n = sum(1 for s in items if ssl_tone(s.get("mode")) == "ok")
    tiles = [{"title": "Strict SSL", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Strict SSL", "kpi_value": strict_n, "kpi_max": max(1, len(items)), "kpi_note": "%d zones" % len(items), "kpi_badge": "OK" if (items and strict_n == len(items)) else ("REVIEW" if items else "UNKNOWN")}]

    def one(s):
        zn = str(s.get("zone") or "-")
        mode = str(s.get("mode") or "unknown")
        tone = ssl_tone(mode)
        r = make_row(zn, "SSL/TLS mode: %s" % mode, open_url=DASH_URL)
        t = {"title": zn, "name": zn, "mode": mode, "state": tone}
        return r, t

    return list_detail("ssl", items, one, tiles, q)


def view_workers(d, q):
    items = d["workers"]
    tiles = [{"title": "Workers", "set": "tiles", "kpi_visual": "number", "kpi_label": "Workers", "kpi_value": len(items), "kpi_note": "Edge scripts", "kpi_badge": "LIVE"}]

    def one(w):
        wn = str(w.get("id") or w.get("name") or "worker")
        mod = str(w.get("modified_on") or "-")[:10]
        r = make_row(wn, "Updated %s" % mod, open_url=DASH_URL)
        t = {"title": wn, "name": wn, "modified": mod, "state": "ok"}
        return r, t

    return list_detail("workers", items, one, tiles, q)


def main():
    raw_view = (sys.argv[1] if len(sys.argv) > 1 else "overview").strip().lower()
    raw_arg = (sys.argv[2] if len(sys.argv) > 2 else "-").strip()
    if raw_arg == "-":
        raw_arg = ""
    if raw_view in VIEWS:
        view, query = raw_view, raw_arg
    else:
        view, query = "overview", (raw_view + (" " + raw_arg if raw_arg else "")).strip()

    d, is_demo, mode_label, failed, notes = load()
    if view == "zones":
        emit(view_zones(d, query))
    if view == "dns":
        emit(view_dns(d, query))
    if view == "ssl":
        emit(view_ssl(d, query))
    if view == "workers":
        emit(view_workers(d, query))
    emit(overview(d, is_demo, mode_label, failed, notes, query))


if __name__ == "__main__":
    main()
