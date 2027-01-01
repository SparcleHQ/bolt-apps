#!/usr/bin/env python3
"""=stripe-billing: Read-only Stripe cockpit for Boltex. STRICTLY GET-only.

Views:    overview | charges | subscriptions | payouts | disputes | customers
Filter:   =stripe-billing <view> <substring>
Key:      BOLT_VAULT_STRIPE_API_KEY (Boltex Vault) -> STRIPE_API_KEY -> ~/.config/bolt-stripe/.env
Demo:     BOLT_SETTING_DEMO_MODE=true, BOLT_APP_FIXTURE=1, or BOLT_STRIPE_FIXTURE=<path>.
"""
import base64
import collections
import datetime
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
DEFAULT_BASE = "https://api.stripe.com"
DASH_URL = "https://dashboard.stripe.com"
ENV_FILE = os.path.expanduser("~/.config/bolt-stripe/.env")
FIXTURE_FILE = os.path.join(HERE, "stripe__fixtures.json")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}\Z")
MAX_BYTES = 4 * 1024 * 1024
MAX_PAGES = 5
WALL_BUDGET_S = 18.0
VIEWS = ("overview", "charges", "subscriptions", "payouts", "disputes", "customers")

PATHS = {
    "balance": "/v1/balance",
    "charges": "/v1/charges?limit=100",
    "subscriptions": "/v1/subscriptions?limit=100&status=all",
    "payouts": "/v1/payouts?limit=100",
    "disputes": "/v1/disputes?limit=100",
    "customers": "/v1/customers?limit=100",
}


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


ZERO_DEC_CURRENCIES = frozenset({
    "bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga",
    "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf",
})


def safe_float(val):
    if isinstance(val, bool) or val is None:
        return 0.0
    try:
        fv = float(val)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return fv if math.isfinite(fv) else 0.0


def safe_int(val):
    return int(round(safe_float(val)))


def major_amount(cents, currency="usd"):
    cur = str(currency or "usd").lower()
    raw = safe_float(cents)
    if cur in ZERO_DEC_CURRENCIES:
        return int(round(raw))
    val = round(raw / 100.0, 2)
    return 0.0 if val == 0.0 else val


def money(cents, currency="usd"):
    cur = str(currency or "usd").lower()
    raw = safe_float(cents)
    val = raw if cur in ZERO_DEC_CURRENCIES else raw / 100.0
    if not math.isfinite(val):
        val = 0.0
    cur_up = cur.upper()
    if cur in ZERO_DEC_CURRENCIES:
        return "{:,.0f} %s".format(round(val)) % cur_up
    val = round(val, 2)
    if val == 0.0:
        val = 0.0
    if cur_up == "USD":
        sign = "-" if val < 0 else ""
        return "%s${:,.2f}".format(abs(val)) % sign
    return "{:,.2f} %s".format(val) % cur_up


def fmt_date(ts):
    if isinstance(ts, bool):
        return "-"
    try:
        n = int(ts or 0)
        if n <= 0:
            return "-"
        return datetime.datetime.fromtimestamp(n, tz=datetime.timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError, OverflowError):
        return "-"


def dash_url(path, oid=""):
    if oid and ID_RE.match(str(oid)):
        return "%s/%s/%s" % (DASH_URL, path, oid)
    return "%s/%s" % (DASH_URL, path)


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
    k = (os.environ.get("BOLT_VAULT_STRIPE_API_KEY") or os.environ.get("STRIPE_API_KEY") or "").strip()
    if k:
        return k
    try:
        text = _read_owner_only_file(ENV_FILE)
        if text:
            for line in text.splitlines():
                line = line.strip()
                if line.startswith("STRIPE_API_KEY="):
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
        state_dir = os.path.join(base_dir, "bolt-stripe")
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


def cache_path(base, key):
    d = _verified_cache_dir()
    if not d:
        return ""
    digest = hashlib.sha256((base + "|" + key).encode("utf-8")).hexdigest()[:24]
    return os.path.join(d, "stripe-cache-%s.json" % digest)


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
        fd, tmp = tempfile.mkstemp(prefix=".stripe-cache-", suffix=".tmp", dir=cache_dir)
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


def _dict_list(val):
    return [x for x in val if isinstance(x, dict)] if isinstance(val, list) else []


def normalize_data(d):
    src = d if isinstance(d, dict) else {}
    bal_raw = src.get("balance") if isinstance(src.get("balance"), dict) else {}
    bal = {
        "available": _dict_list(bal_raw.get("available")),
        "pending": _dict_list(bal_raw.get("pending")),
    }
    return {
        "balance": bal,
        "charges": _dict_list(src.get("charges")),
        "subscriptions": _dict_list(src.get("subscriptions")),
        "payouts": _dict_list(src.get("payouts")),
        "disputes": _dict_list(src.get("disputes")),
        "customers": _dict_list(src.get("customers")),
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
    custom = (os.environ.get("BOLT_STRIPE_FIXTURE") or "").strip()
    path = custom if custom else FIXTURE_FILE
    try:
        return normalize_data(json.loads(_read_bounded_file(path)))
    except (OSError, ValueError):
        emit(error_rows(
            "Could not load fixture file",
            "Invalid or unreadable JSON",
            "Check BOLT_STRIPE_FIXTURE or reinstall =stripe-billing.",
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
        raise ValueError("refusing to send Stripe key to unexpected host")
    return "https://" + expected_host


def http_get_json(base, key, path, timeout=10):
    clean_base = _validate_api_base(base, "api.stripe.com")
    auth = base64.b64encode((key + ":").encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        clean_base + path,
        method="GET",
        headers={
            "Authorization": "Basic " + auth,
            "Accept": "application/json",
            "User-Agent": "Boltex-Stripe/1.0",
        },
    )
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(req, timeout=max(1.0, min(10.0, timeout))) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("response too large")
    return json.loads(raw.decode("utf-8", "replace") or "null")


def http_get(base, key, path, timeout=10):
    data = http_get_json(base, key, path, timeout=timeout)
    if isinstance(data, dict) and isinstance(data.get("data"), list) and "object" in data and data.get("object") == "list":
        return data["data"]
    return data if isinstance(data, (dict, list)) else []


def http_get_paginated(base, key, path, max_pages=MAX_PAGES, deadline=None):
    """Fetch up to max_pages using Stripe's starting_after cursor. Returns (data, truncated, timed_out)."""
    items = []
    seen_cursors = set()
    cur_path = path
    truncated = False
    timed_out = False
    for page in range(max_pages):
        remaining = 10.0 if deadline is None else deadline - time.monotonic()
        if deadline is not None and remaining <= 0:
            timed_out = True
            break
        data = http_get_json(base, key, cur_path, timeout=remaining)
        if not (isinstance(data, dict) and data.get("object") == "list" and isinstance(data.get("data"), list)):
            return (data if isinstance(data, (dict, list)) else []), False, False
        batch = data["data"]
        if not batch:
            break
        items.extend(batch)
        if not data.get("has_more"):
            break
        if page + 1 >= max_pages:
            truncated = True
            break
        last = batch[-1]
        last_id = last.get("id") if isinstance(last, dict) else None
        if not isinstance(last_id, str) or not ID_RE.match(last_id) or last_id in seen_cursors:
            break
        seen_cursors.add(last_id)
        sep = "&" if "?" in path else "?"
        cur_path = "%s%sstarting_after=%s" % (path, sep, urllib.parse.quote(last_id, safe=""))
    return items, truncated, timed_out


def error_rows(title, subtitle, msg):
    return [
        {"title": title, "subtitle": subtitle, "open_url": DASH_URL, "copy_text": "%s: %s" % (title, subtitle)},
        {"title": "Status", "set": "tiles", "kpi_visual": "number", "kpi_label": "Status", "kpi_value": 0, "kpi_note": short(msg, 48), "kpi_badge": "ACTION"},
        {"title": "Stripe API", "set": "summary_tbl", "metric": "Stripe API", "amount": short(subtitle, 32), "state": "error"},
        {"title": "Setup required", "set": "alerts", "tone": "error", "action": msg, "area": "Setup"},
        {"title": "Status", "set": "charge_chart", "label": "Status", "value": 0},
    ]


def load():
    fx_env = os.environ.get("BOLT_APP_FIXTURE")
    custom_fx = (os.environ.get("BOLT_STRIPE_FIXTURE") or "").strip()
    if custom_fx or truthy(os.environ.get("BOLT_SETTING_DEMO_MODE")) or truthy(fx_env):
        return load_fixture(), True, "Demo mode (synthetic sample data)", [], []

    key = find_key()
    if not key:
        emit(error_rows(
            "Add your Stripe restricted key",
            "Open =stripe-billing Settings -> Stripe Restricted API Key",
            "Create a read-only restricted key (rk_live_...) in Stripe and save it in Boltex Vault.",
        ))

    ttl = cache_ttl()
    cpath = cache_path(DEFAULT_BASE, key)
    cached = read_cache(cpath, ttl)
    if cached is not None:
        if isinstance(cached.get("data"), dict):
            raw_notes = cached.get("notes")
            cached_notes = [str(x) for x in raw_notes if isinstance(x, str)] if isinstance(raw_notes, list) else []
            return normalize_data(cached["data"]), False, "Live (cached)", [], cached_notes
        return normalize_data(cached), False, "Live (cached)", [], []

    auth_err = []
    http_err = []
    notes = []
    deadline = time.monotonic() + WALL_BUDGET_S

    def one(item):
        k, p = item
        try:
            if k == "balance":
                return k, http_get(DEFAULT_BASE, key, p), False, False
            val, trunc, t_out = http_get_paginated(DEFAULT_BASE, key, p, max_pages=MAX_PAGES, deadline=deadline)
            return k, val, trunc, t_out
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                auth_err.append(e.code)
            else:
                http_err.append(e.code)
            return k, None, False, False
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return k, None, False, False

    res = {}
    timed_out = False
    with ThreadPoolExecutor(max_workers=5) as ex:
        for k, val, trunc, t_out in ex.map(one, PATHS.items()):
            res[k] = val
            if trunc and isinstance(val, list):
                notes.append("Fetched first %d %s (more available)" % (len(val), k))
            if t_out:
                timed_out = True
                notes.append("%s pagination stopped early due to timeout" % k.title())

    if auth_err and all(v is None for v in res.values()):
        emit(error_rows(
            "Stripe rejected the API key",
            "HTTP %d" % auth_err[0],
            "Verify your read-only Stripe restricted key in =stripe-billing Settings.",
        ))

    if http_err and all(v is None for v in res.values()):
        code = http_err[0]
        emit(error_rows(
            "Could not reach Stripe",
            "HTTP %d" % code,
            "Rate limited by Stripe. Wait a moment and retry." if code == 429 else "Stripe returned an unexpected error. Try again shortly.",
        ))

    if all(v is None for v in res.values()):
        emit(error_rows(
            "Could not reach Stripe",
            "Network error",
            "Check your internet connection, then run =stripe-billing again.",
        ))

    failed = sorted(k for k, v in res.items() if v is None)
    data = normalize_data(res)
    if not failed and not timed_out:
        write_cache(cpath, {"data": data, "notes": notes})
    is_partial = bool(failed or timed_out)
    return data, False, "Live" if not is_partial else "Live (partial)", failed, notes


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


def sum_balance(bal, bucket):
    items = _dict_list(bal.get(bucket)) if isinstance(bal, dict) else []
    if not items:
        return 0, "usd"
    first_cur = str(items[0].get("currency") or "usd").lower()
    total = sum(safe_int(x.get("amount")) for x in items if str(x.get("currency") or "usd").lower() == first_cur)
    return total, first_cur


def estimate_mrr_cents(subs):
    mrr = 0.0
    target_cur = ""
    for s in subs:
        if not isinstance(s, dict) or str(s.get("status") or "").lower() not in ("active", "trialing"):
            continue
        items_obj = s.get("items")
        items = items_obj.get("data") if isinstance(items_obj, dict) else None
        if not isinstance(items, list):
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            price = it.get("price")
            if not isinstance(price, dict):
                continue
            rec = price.get("recurring")
            if not isinstance(rec, dict):
                continue
            item_cur = str(price.get("currency") or "usd").lower()
            if not target_cur:
                target_cur = item_cur
            if item_cur != target_cur:
                continue
            qty = safe_float(it.get("quantity")) if it.get("quantity") is not None else 1.0
            amt = safe_float(price.get("unit_amount")) * qty
            raw_count = safe_int(rec.get("interval_count")) if rec.get("interval_count") is not None else 1
            count = raw_count if raw_count > 0 else 1
            interval = str(rec.get("interval") or "month").lower()
            if interval == "year":
                mrr += (amt / 12.0) / count
            elif interval == "week":
                mrr += (amt * 4.333) / count
            elif interval == "day":
                mrr += (amt * 30.0) / count
            else:
                mrr += amt / count
    if not math.isfinite(mrr):
        mrr = 0.0
    return int(round(mrr)), (target_cur or "usd")


def charge_state_tone(c):
    if c.get("refunded"):
        return "warn", "refunded"
    s = str(c.get("status") or "").lower()
    if s == "succeeded":
        return "ok", "succeeded"
    if s == "pending":
        return "warn", "pending"
    return "error", s or "failed"


def overview(d, is_demo, mode_label, failed, notes=None, query=""):
    avail, cur = sum_balance(d["balance"], "available")
    pend, pend_cur = sum_balance(d["balance"], "pending")
    mrr, mrr_cur = estimate_mrr_cents(d["subscriptions"])
    charges = d["charges"]
    succeeded = [c for c in charges if str(c.get("status") or "").lower() == "succeeded" and not c.get("refunded")]
    failed_ch = [c for c in charges if str(c.get("status") or "").lower() == "failed"]
    refunded = [c for c in charges if c.get("refunded")]
    open_disp = [x for x in d["disputes"] if str(x.get("status") or "").lower() in ("needs_response", "warning_needs_response", "under_review")]
    active_subs = [s for s in d["subscriptions"] if str(s.get("status") or "").lower() == "active"]
    trialing_subs = [s for s in d["subscriptions"] if str(s.get("status") or "").lower() == "trialing"]
    past_due = [s for s in d["subscriptions"] if str(s.get("status") or "").lower() == "past_due"]
    in_transit = [p for p in d["payouts"] if str(p.get("status") or "").lower() in ("in_transit", "pending")]

    badge = "SAMPLE" if is_demo else "LIVE"
    list_rows = [
        make_row("Stripe · %s" % mode_label, "Available %s · Pending %s" % (money(avail, cur), money(pend, pend_cur)), open_url=DASH_URL),
        make_row("Charges · %d recent" % len(charges), "%d succeeded · %d failed" % (len(succeeded), len(failed_ch)), nav_view="charges", nav_label="Charges"),
        make_row("Subscriptions · %d" % len(d["subscriptions"]), "%d active · %d past due · est. MRR %s" % (len(active_subs), len(past_due), money(mrr, mrr_cur)), nav_view="subscriptions", nav_label="Subscriptions"),
        make_row("Payouts · %d" % len(d["payouts"]), "%d in transit" % len(in_transit), nav_view="payouts", nav_label="Payouts"),
        make_row("Disputes · %d" % len(d["disputes"]), "%d need response" % len(open_disp), nav_view="disputes", nav_label="Disputes"),
        make_row("Customers · %d" % len(d["customers"]), "Recent customer directory", nav_view="customers", nav_label="Customers"),
    ]
    if query:
        q = query.lower()
        filt = [r for r in list_rows if q in r["title"].lower() or q in r["subtitle"].lower()]
        if filt:
            list_rows = filt

    tiles = [
        {"title": "Available", "set": "tiles", "kpi_visual": "number", "kpi_label": "Available", "kpi_value": major_amount(avail, cur), "kpi_unit": " " + cur.upper(), "kpi_note": "Pending %s" % money(pend, pend_cur), "kpi_badge": badge},
        {"title": "Est. MRR", "set": "tiles", "kpi_visual": "number", "kpi_label": "Est. MRR", "kpi_value": major_amount(mrr, mrr_cur), "kpi_unit": " " + mrr_cur.upper(), "kpi_note": "%d active, %d trialing" % (len(active_subs), len(trialing_subs)), "kpi_badge": "OK"},
        {"title": "Failed charges", "set": "tiles", "kpi_visual": "number", "kpi_label": "Failed charges", "kpi_value": len(failed_ch), "kpi_note": "%d succeeded" % len(succeeded), "kpi_badge": "REVIEW" if failed_ch else "OK"},
        {"title": "Open disputes", "set": "tiles", "kpi_visual": "number", "kpi_label": "Open disputes", "kpi_value": len(open_disp), "kpi_note": "%d total" % len(d["disputes"]), "kpi_badge": "ACTION" if open_disp else "OK"},
    ]
    summary_tbl = [
        {"title": "Available balance", "set": "summary_tbl", "metric": "Available balance", "amount": money(avail, cur), "state": "ok"},
        {"title": "Pending balance", "set": "summary_tbl", "metric": "Pending balance", "amount": money(pend, pend_cur), "state": "neutral"},
        {"title": "Active subscriptions", "set": "summary_tbl", "metric": "Active subscriptions", "amount": str(len(active_subs)), "state": "ok" if active_subs else "neutral"},
        {"title": "Past-due subscriptions", "set": "summary_tbl", "metric": "Past-due subscriptions", "amount": str(len(past_due)), "state": "warn" if past_due else "ok"},
        {"title": "Open disputes", "set": "summary_tbl", "metric": "Open disputes", "amount": str(len(open_disp)), "state": "error" if open_disp else "ok"},
    ]
    alerts = []
    if failed:
        alerts.append({"title": "Partial data", "set": "alerts", "tone": "warn", "action": "Skipped endpoints: %s (check restricted key read scopes)" % ", ".join(failed), "area": "Auth"})
    for note in notes or []:
        alerts.append({"title": "Scope cap", "set": "alerts", "tone": "neutral", "action": note, "area": "Scope"})
    if open_disp:
        alerts.append({"title": "Disputes", "set": "alerts", "tone": "error", "action": "Respond to %d open dispute(s)" % len(open_disp), "area": "Disputes"})
    if failed_ch:
        alerts.append({"title": "Failed charges", "set": "alerts", "tone": "warn", "action": "Review %d failed charge(s)" % len(failed_ch), "area": "Charges"})
    if past_due:
        alerts.append({"title": "Past due", "set": "alerts", "tone": "warn", "action": "Follow up on %d past-due subscription(s)" % len(past_due), "area": "Subs"})
    if not alerts:
        alerts.append({"title": "All clear", "set": "alerts", "tone": "ok", "action": "No failed charges, disputes, or past-due subscriptions", "area": "Stripe"})
    chart = [
        {"title": "Succeeded", "set": "charge_chart", "label": "Succeeded", "value": len(succeeded)},
        {"title": "Failed", "set": "charge_chart", "label": "Failed", "value": len(failed_ch)},
        {"title": "Refunded", "set": "charge_chart", "label": "Refunded", "value": len(refunded)},
    ]
    return list_rows + tiles + summary_tbl + alerts + chart


def list_detail(view, items, row_fn, tiles, query="", extra_rows=None):
    rows = [make_row("Back to overview", "%s · %d items" % (view.title(), len(items)), nav_view="overview", nav_label="Overview")]
    tbl = []
    q = query.lower().strip()
    idx = 0
    for item in items:
        r, t = row_fn(item)
        hay = (r["title"] + " " + r["subtitle"] + " " + " ".join(str(v) for v in t.values())).lower()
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
        rows.append(make_row(msg, "Clear filter or check read scopes", open_url=DASH_URL))
        tbl.append({"title": msg, "name": msg, "state": "neutral", "set": "rows_tbl"})
    return rows + tiles + (extra_rows or []) + tbl


def view_charges(d, q):
    items = d["charges"]
    ok_n = sum(1 for c in items if str(c.get("status") or "").lower() == "succeeded" and not c.get("refunded"))
    fail_n = sum(1 for c in items if str(c.get("status") or "").lower() == "failed")
    tiles = [
        {"title": "Succeeded", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Succeeded", "kpi_value": ok_n, "kpi_max": max(1, len(items)), "kpi_note": "%d recent" % len(items), "kpi_badge": "OK"},
        {"title": "Failed", "set": "tiles", "kpi_visual": "number", "kpi_label": "Failed", "kpi_value": fail_n, "kpi_note": "Needs retry", "kpi_badge": "REVIEW" if fail_n else "OK"},
    ]

    def one(c):
        bd = c.get("billing_details") if isinstance(c.get("billing_details"), dict) else {}
        who = short(bd.get("name") or bd.get("email") or c.get("description") or c.get("id") or "Charge", 44)
        amt = money(c.get("amount"), c.get("currency"))
        tone, lbl = charge_state_tone(c)
        dt = fmt_date(c.get("created"))
        url = dash_url("payments", c.get("id") or "")
        r = make_row("%s · %s" % (who, amt), "%s · %s" % (lbl, dt), open_url=url, copy_text="%s %s (%s)" % (who, amt, lbl))
        t = {"title": who, "name": who, "amount": amt, "state": tone, "date": dt}
        return r, t

    return list_detail("charges", items, one, tiles, q)


def view_subscriptions(d, q):
    items = d["subscriptions"]
    act = sum(1 for s in items if str(s.get("status") or "").lower() == "active")
    mrr, cur = estimate_mrr_cents(items)
    tiles = [
        {"title": "Active", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Active", "kpi_value": act, "kpi_max": max(1, len(items)), "kpi_note": "%d total" % len(items), "kpi_badge": "OK"},
        {"title": "Est. MRR", "set": "tiles", "kpi_visual": "number", "kpi_label": "Est. MRR", "kpi_value": major_amount(mrr, cur), "kpi_unit": " " + cur.upper(), "kpi_note": "Active + trialing", "kpi_badge": "LIVE"},
    ]

    def one(s):
        st = str(s.get("status") or "unknown").lower()
        tone = "ok" if st == "active" else ("warn" if st in ("trialing", "past_due") else "neutral")
        items_obj = s.get("items")
        it_data = items_obj.get("data") if isinstance(items_obj, dict) else None
        first_it = it_data[0] if isinstance(it_data, list) and it_data and isinstance(it_data[0], dict) else {}
        price = first_it.get("price") if isinstance(first_it.get("price"), dict) else {}
        plan = str(price.get("nickname") or "Plan")
        amt = money(price.get("unit_amount"), price.get("currency"))
        cid = str(s.get("customer") or s.get("id") or "Customer")
        url = dash_url("subscriptions", s.get("id") or "")
        r = make_row("%s · %s" % (cid, plan), "%s · %s" % (st, amt), open_url=url)
        t = {"title": cid, "name": cid, "plan": plan, "state": tone, "amount": amt}
        return r, t

    return list_detail("subscriptions", items, one, tiles, q)


def view_payouts(d, q):
    items = d["payouts"]
    paid = sum(1 for p in items if str(p.get("status") or "").lower() == "paid")
    tiles = [
        {"title": "Paid", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Paid", "kpi_value": paid, "kpi_max": max(1, len(items)), "kpi_note": "%d total" % len(items), "kpi_badge": "OK"},
    ]

    def one(p):
        st = str(p.get("status") or "unknown").lower()
        tone = "ok" if st == "paid" else ("warn" if st in ("in_transit", "pending") else "error")
        amt = money(p.get("amount"), p.get("currency"))
        arr = fmt_date(p.get("arrival_date"))
        pid = str(p.get("id") or "Payout")
        url = dash_url("payouts", p.get("id") or "")
        r = make_row("%s · %s" % (amt, st), "Arrival %s" % arr, open_url=url)
        t = {"title": pid, "name": pid, "amount": amt, "state": tone, "arrival": arr}
        return r, t

    return list_detail("payouts", items, one, tiles, q)


def view_disputes(d, q):
    items = d["disputes"]
    c = collections.Counter(str(x.get("status") or "unknown").lower() for x in items)
    donut = [{"title": k, "set": "dispute_donut", "label": k.replace("_", " ").title(), "value": v} for k, v in c.most_common()]
    if not donut:
        donut = [{"title": "None", "set": "dispute_donut", "label": "No disputes", "value": 1}]

    def one(x):
        st = str(x.get("status") or "unknown").lower()
        tone = "error" if st in ("needs_response", "warning_needs_response", "lost") else ("ok" if st == "won" else "warn")
        amt = money(x.get("amount"), x.get("currency"))
        reason = str(x.get("reason") or "-").replace("_", " ")
        did = str(x.get("id") or "Dispute")
        url = dash_url("disputes", x.get("id") or "")
        r = make_row("%s · %s" % (did, amt), "%s · %s" % (reason, st), open_url=url)
        t = {"title": did, "name": did, "amount": amt, "reason": reason, "state": tone}
        return r, t

    return list_detail("disputes", items, one, [], q, extra_rows=donut)


def view_customers(d, q):
    items = d["customers"]
    tiles = [
        {"title": "Customers", "set": "tiles", "kpi_visual": "number", "kpi_label": "Customers", "kpi_value": len(items), "kpi_note": "Recent accounts", "kpi_badge": "LIVE"},
    ]

    def one(c):
        name = short(c.get("name") or c.get("email") or c.get("id") or "Customer", 44)
        email = str(c.get("email") or "-")
        dt = fmt_date(c.get("created"))
        url = dash_url("customers", c.get("id") or "")
        r = make_row(name, "%s · joined %s" % (email, dt), open_url=url)
        t = {"title": name, "name": name, "email": email, "state": "ok", "created": dt}
        return r, t

    return list_detail("customers", items, one, tiles, q)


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
    if view == "charges":
        emit(view_charges(d, query))
    if view == "subscriptions":
        emit(view_subscriptions(d, query))
    if view == "payouts":
        emit(view_payouts(d, query))
    if view == "disputes":
        emit(view_disputes(d, query))
    if view == "customers":
        emit(view_customers(d, query))
    emit(overview(d, is_demo, mode_label, failed, notes, query))


if __name__ == "__main__":
    main()
