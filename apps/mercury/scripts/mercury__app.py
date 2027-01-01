#!/usr/bin/env python3
"""=mercury: Read-only Mercury banking cockpit for Boltex. STRICTLY GET-only.

Views:    overview | accounts | transactions | treasury | cards
Filter:   =mercury <view> <substring>
Key:      BOLT_VAULT_MERCURY_API_TOKEN (Boltex Vault) -> MERCURY_API_TOKEN -> ~/.config/bolt-mercury/.env
Demo:     BOLT_SETTING_DEMO_MODE=true, BOLT_APP_FIXTURE=1, or BOLT_MERCURY_FIXTURE=<path>.
Privacy:  Masks account & card numbers to last 4 digits ONLY. Never emits routing numbers.
"""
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
DEFAULT_BASE = "https://api.mercury.com"
APP_URL = "https://app.mercury.com"
ENV_FILE = os.path.expanduser("~/.config/bolt-mercury/.env")
FIXTURE_FILE = os.path.join(HERE, "mercury__fixtures.json")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}\Z")
MAX_BYTES = 4 * 1024 * 1024
MAX_PAGES = 5
PAGE_LIMIT = 100
MAX_ACCOUNTS = 20
MAX_TXNS = 500
WALL_BUDGET_S = 18.0
VIEWS = ("overview", "accounts", "transactions", "treasury", "cards")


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


def safe_float(val):
    if isinstance(val, bool) or val is None:
        return 0.0
    try:
        fv = float(val)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return fv if math.isfinite(fv) else 0.0


def safe_float_or_none(val):
    if isinstance(val, bool) or val is None:
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError, OverflowError):
        return None
    return fv if math.isfinite(fv) else None


def safe_str(val, default=""):
    if isinstance(val, bool) or val is None:
        return default
    if isinstance(val, (dict, list, tuple, set)):
        return default
    return str(val)


def money(val):
    v = safe_float(val)
    v = round(v, 2)
    if v == 0.0:
        v = 0.0
    sign = "-" if v < 0 else ""
    return "%s${:,.2f}".format(abs(v)) % sign


def last4(raw):
    s = safe_str(raw)
    digits = "".join(ch for ch in s if "0" <= ch <= "9")
    return "****" + digits[-4:] if len(digits) >= 4 else "****"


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
    k = (os.environ.get("BOLT_VAULT_MERCURY_API_TOKEN") or os.environ.get("MERCURY_API_TOKEN") or "").strip()
    if k:
        return k
    try:
        text = _read_owner_only_file(ENV_FILE)
        if text:
            for line in text.splitlines():
                line = line.strip()
                if line.startswith("MERCURY_API_TOKEN="):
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
        state_dir = os.path.join(base_dir, "bolt-mercury")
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
    return os.path.join(d, "mercury-cache-%s.json" % digest)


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
        fd, tmp = tempfile.mkstemp(prefix=".mercury-cache-", suffix=".tmp", dir=cache_dir)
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


def sanitize_accounts(raw_accounts):
    out = []
    for a in raw_accounts if isinstance(raw_accounts, list) else []:
        if not isinstance(a, dict):
            continue
        out.append({
            "id": safe_str(a.get("id")),
            "name": safe_str(a.get("name"), "Account") or "Account",
            "kind": safe_str(a.get("kind"), "checking") or "checking",
            "status": safe_str(a.get("status"), "active") or "active",
            "availableBalance": safe_float(a.get("availableBalance")),
            "currentBalance": safe_float(a.get("currentBalance")),
            "mask": last4(a.get("accountNumber") if isinstance(a.get("accountNumber"), str) and a.get("accountNumber").strip() else a.get("mask")),
        })
    return out


def sanitize_treasury(raw_treasury):
    out = []
    for t in raw_treasury if isinstance(raw_treasury, list) else []:
        if not isinstance(t, dict):
            continue
        out.append({
            "id": safe_str(t.get("id")),
            "name": safe_str(t.get("name"), "Treasury Account") or "Treasury Account",
            "status": safe_str(t.get("status"), "active") or "active",
            "availableBalance": safe_float_or_none(t.get("availableBalance")),
            "currentBalance": safe_float_or_none(t.get("currentBalance")),
        })
    return out


def sanitize_transactions(raw_txns):
    out = []
    for tx in raw_txns if isinstance(raw_txns, list) else []:
        if not isinstance(tx, dict):
            continue
        out.append({
            "id": safe_str(tx.get("id")),
            "accountName": safe_str(tx.get("accountName")),
            "counterpartyName": safe_str(tx.get("counterpartyName")),
            "bankDescription": safe_str(tx.get("bankDescription")),
            "amount": safe_float(tx.get("amount")),
            "status": safe_str(tx.get("status"), "unknown") or "unknown",
            "kind": safe_str(tx.get("kind")),
            "postedAt": safe_str(tx.get("postedAt")),
            "createdAt": safe_str(tx.get("createdAt")),
        })
    return out


def sanitize_cards(raw_cards):
    out = []
    for c in raw_cards if isinstance(raw_cards, list) else []:
        if not isinstance(c, dict):
            continue
        raw_l4 = safe_str(c.get("lastFourDigits"))
        digits = "".join(ch for ch in raw_l4 if "0" <= ch <= "9")
        l4 = digits[-4:] if len(digits) >= 4 else "****"
        out.append({
            "id": safe_str(c.get("id")),
            "nameOnCard": safe_str(c.get("nameOnCard"), "Card") or "Card",
            "lastFourDigits": l4,
            "network": safe_str(c.get("network")),
            "kind": safe_str(c.get("kind"), "debit") or "debit",
            "status": safe_str(c.get("status"), "active") or "active",
        })
    return out


def normalize_data(d):
    src = d if isinstance(d, dict) else {}
    return {
        "accounts": sanitize_accounts(src.get("accounts")),
        "treasury": sanitize_treasury(src.get("treasury")),
        "transactions": sanitize_transactions(src.get("transactions")),
        "cards": sanitize_cards(src.get("cards")),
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
    custom = (os.environ.get("BOLT_MERCURY_FIXTURE") or "").strip()
    path = custom if custom else FIXTURE_FILE
    try:
        return normalize_data(json.loads(_read_bounded_file(path)))
    except (OSError, ValueError):
        emit(error_rows(
            "Could not load fixture file",
            "Invalid or unreadable JSON",
            "Check BOLT_MERCURY_FIXTURE or reinstall =mercury.",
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
        raise ValueError("refusing to send Mercury token to unexpected host")
    return "https://" + expected_host


def http_get(base, key, path, timeout=10):
    clean_base = _validate_api_base(base, "api.mercury.com")
    req = urllib.request.Request(
        clean_base + path,
        method="GET",
        headers={
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
            "User-Agent": "Boltex-Mercury/1.0",
        },
    )
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(req, timeout=max(1.0, min(10.0, timeout))) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("response too large")
    return json.loads(raw.decode("utf-8", "replace") or "null")


def error_rows(title, subtitle, msg):
    return [
        {"title": title, "subtitle": subtitle, "open_url": APP_URL, "copy_text": "%s: %s" % (title, subtitle)},
        {"title": "Status", "set": "tiles", "kpi_visual": "number", "kpi_label": "Status", "kpi_value": 0, "kpi_note": short(msg, 48), "kpi_badge": "ACTION"},
        {"title": "Mercury API", "set": "acct_tbl", "name": "Mercury API", "kind": "-", "balance": short(subtitle, 32), "state": "error"},
        {"title": "Setup required", "set": "alerts", "tone": "error", "action": msg, "area": "Setup"},
        {"title": "Status", "set": "acct_chart", "label": "Status", "value": 0},
    ]


def load():
    fx_env = os.environ.get("BOLT_APP_FIXTURE")
    custom_fx = (os.environ.get("BOLT_MERCURY_FIXTURE") or "").strip()
    if custom_fx or truthy(os.environ.get("BOLT_SETTING_DEMO_MODE")) or truthy(fx_env):
        return load_fixture(), True, "Demo mode (synthetic sample data)", [], []

    key = find_key()
    if not key:
        emit(error_rows(
            "Add your Mercury API token",
            "Open =mercury Settings -> Mercury Read-Only API Token",
            "Create a Read Only token in Mercury and save it in Boltex Vault.",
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

    deadline = time.monotonic() + WALL_BUDGET_S

    def fetch_cursor_pages(base_path, list_key, max_pages=MAX_PAGES):
        """Fetch Mercury list endpoint using page.nextPage / start_after cursor.

        Returns (items, ok, err_code, truncated, timed_out).
        """
        items = []
        seen_cursors = set()
        cur_path = base_path
        truncated = False
        for page in range(max_pages):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return (items if items else None), bool(items), None, False, True
            try:
                data = http_get(DEFAULT_BASE, key, cur_path, timeout=remaining)
            except urllib.error.HTTPError as e:
                return (items if items else None), False, e.code, False, False
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
                return (items if items else None), False, None, False, False
            if isinstance(data, dict) and isinstance(data.get(list_key), list):
                batch = data[list_key]
                page_meta = data.get("page") if isinstance(data.get("page"), dict) else {}
                next_cur = page_meta.get("nextPage")
            elif isinstance(data, list):
                items.extend(data)
                break
            else:
                return (items if items else None), False, None, False, False
            if not batch:
                break
            items.extend(batch)
            if not isinstance(next_cur, str) or not next_cur or next_cur in seen_cursors:
                break
            if page + 1 >= max_pages:
                truncated = True
                break
            seen_cursors.add(next_cur)
            sep = "&" if "?" in base_path else "?"
            cur_path = "%s%sstart_after=%s" % (base_path, sep, urllib.parse.quote(next_cur, safe=""))
        return items, True, None, truncated, False

    def fetch_offset_pages(base_path, list_key, limit=PAGE_LIMIT, max_pages=MAX_PAGES):
        """Fetch Mercury transactions endpoint using limit/offset and total.

        Returns (items, ok, err_code, truncated, timed_out).
        """
        items = []
        offset = 0
        truncated = False
        for page in range(max_pages):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return (items if items else None), bool(items), None, False, True
            sep = "&" if "?" in base_path else "?"
            cur_path = "%s%slimit=%d&offset=%d" % (base_path, sep, limit, offset)
            try:
                data = http_get(DEFAULT_BASE, key, cur_path, timeout=remaining)
            except urllib.error.HTTPError as e:
                return (items if items else None), False, e.code, False, False
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
                return (items if items else None), False, None, False, False
            if isinstance(data, dict) and isinstance(data.get(list_key), list):
                batch = data[list_key]
                raw_total = data.get("total")
                total = raw_total if isinstance(raw_total, int) and not isinstance(raw_total, bool) and raw_total >= 0 else None
            elif isinstance(data, list):
                items.extend(data)
                break
            else:
                return (items if items else None), False, None, False, False
            if not batch:
                break
            items.extend(batch)
            offset += len(batch)
            if total is not None:
                if offset >= total:
                    break
            elif len(batch) < limit:
                break
            if page + 1 >= max_pages:
                truncated = True
                break
        return items, True, None, truncated, False

    with ThreadPoolExecutor(max_workers=3) as ex:
        fa = ex.submit(fetch_cursor_pages, "/api/v1/accounts", "accounts")
        ft = ex.submit(fetch_cursor_pages, "/api/v1/treasury", "accounts")
        fc = ex.submit(fetch_cursor_pages, "/api/v1/cards", "cards")
        raw_accts, ok_a, err_a, trunc_a, to_a = fa.result()
        raw_treas, ok_t, _, trunc_t, to_t = ft.result()
        raw_cards, ok_c, _, trunc_c, to_c = fc.result()

    if raw_accts is None:
        if err_a in (401, 403):
            emit(error_rows(
                "Mercury rejected the token",
                "HTTP %d" % err_a,
                "Verify your Read Only Mercury API token in =mercury Settings.",
            ))
        if err_a is not None:
            emit(error_rows(
                "Could not reach Mercury",
                "HTTP %d" % err_a,
                "Rate limited by Mercury. Wait a moment and retry." if err_a == 429 else "Mercury returned an unexpected error. Try again shortly.",
            ))
        emit(error_rows(
            "Could not reach Mercury",
            "Network error",
            "Check your internet connection, then run =mercury again.",
        ))

    accts = sanitize_accounts(raw_accts)
    txns = []
    failed = []
    notes = []
    timed_out = bool(to_a or to_t or to_c)
    if not ok_a:
        failed.append("accounts")
    elif trunc_a:
        notes.append("Fetched first %d accounts (more available)" % len(accts))
    if to_a:
        notes.append("Accounts pagination stopped early due to timeout")
    if not ok_t:
        failed.append("treasury")
    elif trunc_t:
        notes.append("Fetched first %d treasury accounts (more available)" % len(raw_treas or []))
    if to_t:
        notes.append("Treasury pagination stopped early due to timeout")
    if not ok_c:
        failed.append("cards")
    elif trunc_c:
        notes.append("Fetched first %d cards (more available)" % len(raw_cards or []))
    if to_c:
        notes.append("Cards pagination stopped early due to timeout")

    def collect(acct):
        aid = acct.get("id") or ""
        if not ID_RE.match(aid):
            return [], True, False, False
        items, ok, _, trunc, t_out = fetch_offset_pages("/api/v1/account/%s/transactions" % aid, "transactions")
        if not items:
            return [], ok, False, t_out
        res = []
        for t in items:
            if isinstance(t, dict):
                row = dict(t)
                row["accountName"] = acct.get("name") or "Account"
                res.append(row)
        return res, ok, trunc, t_out

    txn_truncated = False
    txn_timed_out = False
    with ThreadPoolExecutor(max_workers=4) as ex:
        for batch, ok, trunc, t_out in ex.map(collect, accts[:MAX_ACCOUNTS]):
            if not ok:
                failed.append("transactions")
            if trunc:
                txn_truncated = True
            if t_out:
                txn_timed_out = True
            txns.extend(batch)

    if len(accts) > MAX_ACCOUNTS:
        notes.append("Transactions loaded for first %d of %d accounts" % (MAX_ACCOUNTS, len(accts)))
    if txn_truncated:
        notes.append("Transaction pagination capped at %d pages per account" % MAX_PAGES)
    if txn_timed_out:
        timed_out = True
        notes.append("Transaction pagination stopped early due to timeout")
    if len(txns) > MAX_TXNS:
        notes.append("Showing latest %d of %d fetched transactions" % (MAX_TXNS, len(txns)))

    txns.sort(key=lambda t: str(t.get("postedAt") or t.get("createdAt") or ""), reverse=True)
    # Re-sanitize before writing cache so full account/routing numbers are never persisted
    data = normalize_data({
        "accounts": accts,
        "treasury": raw_treas or [],
        "transactions": txns[:MAX_TXNS],
        "cards": raw_cards or [],
    })
    if not failed and not timed_out:
        write_cache(cpath, {"data": data, "notes": notes})
    is_partial = bool(failed or timed_out)
    return data, False, "Live" if not is_partial else "Live (partial)", sorted(set(failed)), notes


def make_row(title, subtitle, open_url=None, copy_text=None, nav_view=None, nav_label=None, **extra):
    url = open_url or APP_URL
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


def treasury_balance(item):
    avail = item.get("availableBalance")
    if avail is not None:
        return safe_float(avail)
    return safe_float(item.get("currentBalance"))


def finite_or_zero(val):
    return val if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val) else 0.0


def flow_totals(txns):
    inflow = finite_or_zero(sum(safe_float(t.get("amount")) for t in txns if safe_float(t.get("amount")) > 0))
    outflow = finite_or_zero(sum(abs(safe_float(t.get("amount"))) for t in txns if safe_float(t.get("amount")) < 0))
    return inflow, outflow


def overview(d, is_demo, mode_label, failed, notes=None, query=""):
    accts = d["accounts"]
    treas = d["treasury"]
    txns = d["transactions"]
    cards = d["cards"]
    bank_cash = finite_or_zero(sum(safe_float(a.get("availableBalance")) for a in accts))
    treas_cash = finite_or_zero(sum(treasury_balance(t) for t in treas))
    total_cash = finite_or_zero(bank_cash + treas_cash)
    inflow, outflow = flow_totals(txns)
    net = finite_or_zero(inflow - outflow)
    pending = [t for t in txns if str(t.get("status") or "").lower() == "pending"]
    runway_mo = finite_or_zero(round(total_cash / abs(net), 1)) if net < -1 else 0
    runway_note = "Recent net %s" % money(net) if net < -1 else "Cash+ (net %s)" % money(net)
    runway_badge = "TRACK" if net < -1 else "OK"

    badge = "SAMPLE" if is_demo else "LIVE"
    list_rows = [
        make_row("Mercury · %s" % mode_label, "Total cash %s · %d accounts" % (money(total_cash), len(accts)), open_url=APP_URL),
        make_row("Accounts · %d" % len(accts), "Checking/savings %s" % money(bank_cash), nav_view="accounts", nav_label="Accounts"),
        make_row("Transactions · %d recent" % len(txns), "%d pending · Net %s" % (len(pending), money(net)), nav_view="transactions", nav_label="Transactions"),
        make_row("Treasury · %d" % len(treas), money(treas_cash), nav_view="treasury", nav_label="Treasury"),
        make_row("Cards · %d" % len(cards), "%d active" % sum(1 for c in cards if str(c.get("status") or "").lower() == "active"), nav_view="cards", nav_label="Cards"),
    ]
    if query:
        q = query.lower()
        filt = [r for r in list_rows if q in r["title"].lower() or q in r["subtitle"].lower()]
        if filt:
            list_rows = filt

    tiles = [
        {"title": "Total Cash", "set": "tiles", "kpi_visual": "number", "kpi_label": "Total Cash", "kpi_value": round(total_cash, 2), "kpi_unit": " USD", "kpi_note": "Bank + Treasury", "kpi_badge": badge},
        {"title": "Est. Runway", "set": "tiles", "kpi_visual": "number", "kpi_label": "Est. Runway", "kpi_value": runway_mo, "kpi_unit": " mo", "kpi_note": runway_note, "kpi_badge": runway_badge},
        {"title": "Inflow", "set": "tiles", "kpi_visual": "number", "kpi_label": "Recent Inflow", "kpi_value": round(inflow, 2), "kpi_unit": " USD", "kpi_note": "Sample window", "kpi_badge": "OK"},
        {"title": "Outflow", "set": "tiles", "kpi_visual": "number", "kpi_label": "Recent Outflow", "kpi_value": round(outflow, 2), "kpi_unit": " USD", "kpi_note": "%d pending" % len(pending), "kpi_badge": "REVIEW" if pending else "OK"},
    ]
    acct_tbl = [
        {"title": a["name"], "set": "acct_tbl", "name": "%s (%s)" % (a["name"], a["mask"]), "kind": a["kind"], "balance": money(a["availableBalance"]), "state": "ok" if a["status"].lower() == "active" else "warn"}
        for a in accts
    ]
    if treas:
        acct_tbl.append({"title": "Treasury", "set": "acct_tbl", "name": "Treasury", "kind": "treasury", "balance": money(treas_cash), "state": "ok"})
    alerts = []
    if failed:
        alerts.append({"title": "Partial data", "set": "alerts", "tone": "warn", "action": "Skipped endpoints: %s" % ", ".join(failed), "area": "API"})
    for note in notes or []:
        alerts.append({"title": "Scope cap", "set": "alerts", "tone": "neutral", "action": note, "area": "Scope"})
    if pending:
        alerts.append({"title": "Pending", "set": "alerts", "tone": "warn", "action": "%d pending transaction(s)" % len(pending), "area": "Txns"})
    if not alerts:
        alerts.append({"title": "Healthy", "set": "alerts", "tone": "ok", "action": "All accounts active and synced", "area": "Mercury"})
    chart = [{"title": a["name"], "set": "acct_chart", "label": short(a["name"], 16), "value": int(round(safe_float(a["availableBalance"])))} for a in accts]
    if treas_cash > 0:
        chart.append({"title": "Treasury", "set": "acct_chart", "label": "Treasury", "value": int(round(safe_float(treas_cash)))})
    if not chart:
        chart = [{"title": "Empty", "set": "acct_chart", "label": "Cash", "value": 0}]
    return list_rows + tiles + acct_tbl + alerts + chart


def list_detail(view, items, row_fn, tiles, query=""):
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
        rows.append(make_row(msg, "Clear filter or check token read scopes", open_url=APP_URL))
        tbl.append({"title": msg, "name": msg, "state": "neutral", "set": "rows_tbl"})
    return rows + tiles + tbl


def view_accounts(d, q):
    items = d["accounts"]
    tot = finite_or_zero(sum(safe_float(a.get("availableBalance")) for a in items))
    tiles = [{"title": "Bank Cash", "set": "tiles", "kpi_visual": "number", "kpi_label": "Bank Cash", "kpi_value": round(tot, 2), "kpi_unit": " USD", "kpi_note": "%d accounts" % len(items), "kpi_badge": "LIVE"}]

    def one(a):
        tone = "ok" if a["status"].lower() == "active" else "warn"
        r = make_row("%s (%s)" % (a["name"], a["mask"]), "%s · %s" % (a["kind"], money(a["availableBalance"])), open_url=APP_URL)
        t = {"title": a["name"], "name": a["name"], "mask": a["mask"], "balance": money(a["availableBalance"]), "state": tone}
        return r, t

    return list_detail("accounts", items, one, tiles, q)


def view_transactions(d, q):
    items = d["transactions"]
    inflow, outflow = flow_totals(items)
    tiles = [
        {"title": "Inflow", "set": "tiles", "kpi_visual": "number", "kpi_label": "Inflow", "kpi_value": round(inflow, 2), "kpi_unit": " USD", "kpi_note": "%d txns" % len(items), "kpi_badge": "OK"},
        {"title": "Outflow", "set": "tiles", "kpi_visual": "number", "kpi_label": "Outflow", "kpi_value": round(outflow, 2), "kpi_unit": " USD", "kpi_note": "Gross debits", "kpi_badge": "TRACK"},
    ]

    def one(tx):
        who = short(tx.get("counterpartyName") or tx.get("bankDescription") or "Transaction", 40)
        amt = money(tx.get("amount"))
        st = str(tx.get("status") or "unknown").lower()
        tone = "ok" if st in ("sent", "completed") else ("warn" if st == "pending" else "error")
        dt = str(tx.get("postedAt") or tx.get("createdAt") or "-")[:10]
        r = make_row("%s · %s" % (who, amt), "%s · %s · %s" % (st, dt, tx.get("accountName") or ""), open_url=APP_URL)
        t = {"title": who, "name": who, "amount": amt, "state": tone, "date": dt}
        return r, t

    return list_detail("transactions", items, one, tiles, q)


def view_treasury(d, q):
    items = d["treasury"]
    tot = finite_or_zero(sum(treasury_balance(x) for x in items))
    tiles = [{"title": "Treasury", "set": "tiles", "kpi_visual": "number", "kpi_label": "Treasury", "kpi_value": round(tot, 2), "kpi_unit": " USD", "kpi_note": "%d accounts" % len(items), "kpi_badge": "OK"}]

    def one(x):
        nm = str(x.get("name") or "Treasury Account")
        bal = money(treasury_balance(x))
        st = str(x.get("status") or "active").lower()
        tone = "ok" if st == "active" else "warn"
        r = make_row(nm, "%s · %s" % (bal, st), open_url=APP_URL)
        t = {"title": nm, "name": nm, "balance": bal, "state": tone}
        return r, t

    return list_detail("treasury", items, one, tiles, q)


def view_cards(d, q):
    items = d["cards"]
    act = sum(1 for c in items if c["status"].lower() == "active")
    tiles = [{"title": "Active Cards", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Active Cards", "kpi_value": act, "kpi_max": max(1, len(items)), "kpi_note": "%d total" % len(items), "kpi_badge": "OK"}]

    def one(c):
        nm = c["nameOnCard"]
        l4 = "****" + c["lastFourDigits"].lstrip("*")
        st = c["status"].lower()
        tone = "ok" if st == "active" else "warn"
        r = make_row("%s (%s)" % (nm, l4), "%s · %s" % (c["kind"], st), open_url=APP_URL)
        t = {"title": nm, "name": nm, "last4": l4, "kind": c["kind"], "state": tone}
        return r, t

    return list_detail("cards", items, one, tiles, q)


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
    if view == "accounts":
        emit(view_accounts(d, query))
    if view == "transactions":
        emit(view_transactions(d, query))
    if view == "treasury":
        emit(view_treasury(d, query))
    if view == "cards":
        emit(view_cards(d, query))
    emit(overview(d, is_demo, mode_label, failed, notes, query))


if __name__ == "__main__":
    main()
