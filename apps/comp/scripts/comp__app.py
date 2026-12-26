#!/usr/bin/env python3
"""=comp: Comp AI compliance cockpit for Boltex. STRICTLY READ-ONLY (GET only).

Views:    overview | controls | devices | people | policies | risks | tasks | vendors
Filter:   =comp <view> <substring>
Key:      BOLT_VAULT_COMP_API_KEY (Boltex Vault) -> COMP_API_KEY -> ~/.config/bolt-comp/.env
Demo:     BOLT_SETTING_DEMO_MODE=true, BOLT_APP_FIXTURE=1, BOLT_COMP_FIXTURE=<path>, or no key.
Cache:    BOLT_SETTING_CACHE_TTL seconds (default 45, 0 disables). Never caches or prints the key.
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
DEFAULT_BASE = "https://api.trycomp.ai"
APP_URL = "https://app.trycomp.ai"
TRUST_BASE = "https://trust.inc/"
ENV_FILE = os.path.expanduser("~/.config/bolt-comp/.env")
FIXTURE_FILE = os.path.join(HERE, "comp__fixtures.json")
HOST_RE = re.compile(r"^(?=.{1,253}\Z)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\Z")
MAX_BYTES = 4 * 1024 * 1024
VIEWS = ("overview", "controls", "devices", "people", "policies", "risks", "tasks", "vendors")

PATHS = {
    "organization": "/v1/organization",
    "tasks": "/v1/tasks",
    "policies": "/v1/policies?excludeContent=true",
    "people": "/v1/people",
    "controls": "/v1/controls",
    "risks": "/v1/risks",
    "vendors": "/v1/vendors",
    "devices": "/v1/devices",
    "frameworks": "/v1/frameworks",
    "trust": "/v1/trust-portal/settings",
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def truthy(val):
    return str(val or "").strip().lower() in ("1", "true", "yes", "on")


def emit(rows):
    print(json.dumps(rows))
    sys.exit(0)


def st(x):
    return str((x or {}).get("status") or "").strip().lower()


def nm(x, fallback="(untitled)"):
    obj = x if isinstance(x, dict) else {}
    u = obj.get("user") if isinstance(obj.get("user"), dict) else {}
    val = (
        obj.get("title")
        or obj.get("name")
        or u.get("name")
        or obj.get("computer_name")
        or obj.get("display_name")
        or obj.get("hostname")
        or u.get("email")
        or obj.get("email")
        or fallback
    )
    return " ".join(str(val).split()) or fallback


def person_email(p):
    obj = p if isinstance(p, dict) else {}
    u = obj.get("user") if isinstance(obj.get("user"), dict) else {}
    return str(u.get("email") or obj.get("email") or "").strip()


def human(s):
    return str(s or "none").replace("_", " ").strip()


def pct(n, d):
    return round(100 * n / d) if d else 0


def counts(items, f):
    c = collections.Counter(human(f(x)) for x in items)
    return ", ".join("%d %s" % (n, k) for k, n in c.most_common()) or "none"


def latest(items):
    ts = [str(x.get("updatedAt") or "") for x in items if isinstance(x, dict) and x.get("updatedAt")]
    return max(ts)[:10] if ts else "-"


def short(s, n=64):
    t = " ".join(str(s or "").split())
    return t if len(t) <= n else t[: n - 1] + "..."


def clean_url(url, fallback=APP_URL):
    raw = str(url or "").strip()
    if not raw or any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in raw):
        return fallback
    try:
        u = urllib.parse.urlparse(raw)
        port = u.port
    except ValueError:
        return fallback
    if (
        u.scheme == "https"
        and u.hostname
        and HOST_RE.match(u.hostname)
        and u.username is None
        and u.password is None
        and "@" not in (u.netloc or "")
        and (port is None or 1 <= port <= 65535)
    ):
        return raw
    return fallback


def resolve_base():
    raw = (os.environ.get("BOLT_SETTING_API_BASE") or DEFAULT_BASE).strip().rstrip("/") or DEFAULT_BASE
    if any(ord(ch) < 32 or ord(ch) == 127 or ch.isspace() for ch in raw):
        return DEFAULT_BASE, False
    try:
        u = urllib.parse.urlparse(raw)
        port = u.port
    except ValueError:
        return DEFAULT_BASE, False
    if (
        u.scheme == "https"
        and (u.hostname or "").lower() == "api.trycomp.ai"
        and u.username is None
        and u.password is None
        and "@" not in (u.netloc or "")
        and port in (None, 443)
        and u.path in ("", "/")
        and not u.query
        and not u.fragment
    ):
        return DEFAULT_BASE, True
    return DEFAULT_BASE, False


def _read_owner_only_file(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            return None
        if info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            return None
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            fd = -1
            return f.read()
    finally:
        if fd >= 0:
            os.close(fd)


def find_key():
    k = (os.environ.get("BOLT_VAULT_COMP_API_KEY") or os.environ.get("COMP_API_KEY") or "").strip()
    if k:
        return k
    try:
        text = _read_owner_only_file(ENV_FILE)
        if text is None:
            return ""
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("COMP_API_KEY="):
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
        state_dir = os.path.join(base_dir, "bolt-comp")
    dir_fd = -1
    try:
        if os.path.islink(state_dir):
            return ""
        os.makedirs(state_dir, mode=0o700, exist_ok=True)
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
    state_dir = _verified_cache_dir()
    if not state_dir:
        return ""
    digest = hashlib.sha256((base + "|" + key).encode("utf-8")).hexdigest()[:24]
    return os.path.join(state_dir, "comp-cache-%s.json" % digest)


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
        if info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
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
        fd, tmp = tempfile.mkstemp(prefix=".comp-cache-", suffix=".tmp", dir=cache_dir)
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
    out = {}
    for k in PATHS:
        val = d.get(k) if isinstance(d, dict) else None
        if k in ("organization", "trust"):
            out[k] = val if isinstance(val, dict) else {}
        else:
            out[k] = val if isinstance(val, list) else []
    return out


def load_fixture():
    custom = (os.environ.get("BOLT_COMP_FIXTURE") or "").strip()
    path = custom if custom else FIXTURE_FILE
    with open(path, "r", encoding="utf-8") as f:
        return normalize_data(json.load(f))


def http_get(base, key, path):
    parsed = urllib.parse.urlparse(base)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != "api.trycomp.ai":
        raise ValueError("refusing to send API key to unexpected host")
    req = urllib.request.Request(
        base + path,
        method="GET",
        headers={"X-API-Key": key, "Accept": "application/json", "User-Agent": "Boltex-CompAI/2.0"},
    )
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(req, timeout=10) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("response too large")
    data = json.loads(raw.decode("utf-8", "replace") or "null")
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    return data if data is not None else []


def error_rows(title, subtitle, msg):
    return [
        {
            "title": title,
            "subtitle": subtitle,
            "open_url": APP_URL,
            "copy_text": "%s: %s" % (title, subtitle),
            "readiness_pct": 0,
        },
        {
            "title": "Status",
            "set": "tiles",
            "kpi_visual": "ring",
            "kpi_label": "Readiness",
            "kpi_value": 0,
            "kpi_max": 100,
            "kpi_note": short(msg, 48),
            "kpi_badge": "ACTION",
        },
        {
            "title": "Comp AI API",
            "set": "fw_table",
            "framework": "Comp AI API",
            "status_label": short(subtitle, 32),
            "status": "error",
            "portal": "neutral",
        },
        {
            "title": "Setup required",
            "set": "next_up",
            "tone": "error",
            "action": msg,
            "area": "Setup",
        },
        {
            "title": "Status",
            "set": "inventory",
            "label": "Status",
            "value": 0,
        },
    ]


def load():
    fx_env = os.environ.get("BOLT_APP_FIXTURE")
    custom_fx = (os.environ.get("BOLT_COMP_FIXTURE") or "").strip()
    demo_setting = truthy(os.environ.get("BOLT_SETTING_DEMO_MODE"))
    if custom_fx or demo_setting or truthy(fx_env):
        return load_fixture(), True, "Demo mode (synthetic sample data)"

    key = find_key()
    if not key:
        if fx_env == "0":
            emit(error_rows(
                "Add your Comp AI API key",
                "Open =comp Settings -> Comp AI API Key",
                "Save your read-only Comp AI API key in Boltex Vault (Settings -> Comp AI API Key).",
            ))
        return load_fixture(), True, "Sample preview (add API key in Settings for live data)"

    base, valid_base = resolve_base()
    if not valid_base:
        emit(error_rows(
            "Invalid API Base URL",
            "Use https://api.trycomp.ai",
            "Update Comp AI API Base URL in =comp Settings to https://api.trycomp.ai.",
        ))

    ttl = cache_ttl()
    cpath = cache_path(base, key)
    cached = read_cache(cpath, ttl)
    if cached is not None:
        return normalize_data(cached), False, "Live (cached)"

    auth_err = []

    def one(item):
        k, p = item
        try:
            return k, http_get(base, key, p)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                auth_err.append(e.code)
            return k, None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return k, None

    with ThreadPoolExecutor(max_workers=5) as ex:
        res = dict(ex.map(one, PATHS.items()))

    if auth_err:
        emit(error_rows(
            "Comp AI rejected the API key",
            "HTTP %d" % auth_err[0],
            "Check your read-only Comp AI API key in =comp Settings.",
        ))

    if res.get("tasks") is None and res.get("policies") is None:
        emit(error_rows(
            "Could not reach Comp AI",
            "Network error",
            "Check your internet connection or API Base URL, then run =comp again.",
        ))

    failed = sorted(k for k, v in res.items() if v is None)
    data = normalize_data(res)
    if failed:
        data["_failed"] = failed
        return data, False, "Live (partial: %s unavailable)" % ", ".join(failed)

    write_cache(cpath, data)
    return data, False, "Live"


def open_act(url, label="Open"):
    return {"id": "open", "kind": "url", "url_template": clean_url(url), "label": label}


def copy_act(text, label="Copy"):
    return {"id": "copy", "kind": "composer", "insert": str(text), "label": label}


SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")


def trust_url(trust):
    dom = str(trust.get("domain") or "").strip()
    if dom and trust.get("domainVerified") is True and HOST_RE.match(dom):
        return clean_url("https://" + dom)
    slug = str(trust.get("friendlyUrl") or "").strip()
    if slug and SLUG_RE.match(slug) and ".." not in slug:
        return clean_url(TRUST_BASE + slug)
    return APP_URL


def trust_host_label(trust):
    url = trust_url(trust)
    return url.replace("https://", "").rstrip("/")


def fw_status_tone(val):
    s = str(val or "").strip().lower()
    if s in ("compliant", "certified", "active", "complete", "completed", "issued"):
        return "ok"
    if s in ("in_progress", "in progress", "started", "audit", "pending"):
        return "warn"
    return "neutral"


def fw_status_label(enabled, val):
    if not enabled and not val:
        return "Hidden"
    s = str(val or "started").strip().lower()
    if s == "in_progress":
        return "In progress"
    if s == "compliant":
        return "Compliant"
    if s == "certified":
        return "Certified"
    if s == "started":
        return "Started" if enabled else "Not public"
    return human(s).title()


def build_frameworks(d):
    trust = d["trust"]
    spec = [
        ("SOC 2 Type 1", "soc2type1", "soc2type1Status"),
        ("SOC 2 Type 2", "soc2type2", "soc2type2Status"),
        ("ISO 27001", "iso27001", "iso27001Status"),
        ("GDPR", "gdpr", "gdprStatus"),
        ("HIPAA", "hipaa", "hipaaStatus"),
    ]
    rows = []
    seen = set()
    for label, flag_key, status_key in spec:
        enabled = bool(trust.get(flag_key))
        raw_status = trust.get(status_key)
        if enabled or raw_status:
            seen.add(label.lower())
            rows.append({
                "framework": label,
                "status_label": fw_status_label(enabled, raw_status),
                "status": fw_status_tone(raw_status) if enabled else "neutral",
                "portal": "ok" if enabled else "neutral",
            })
    for f in d["frameworks"]:
        fw_obj = f.get("framework") if isinstance(f, dict) else None
        name = str((fw_obj or {}).get("name") or (f.get("name") if isinstance(f, dict) else "") or "").strip()
        if name and name.lower() not in seen:
            rows.append({
                "framework": name,
                "status_label": "Tracking",
                "status": "warn",
                "portal": "neutral",
            })
    if not rows:
        rows.append({
            "framework": "No frameworks yet",
            "status_label": "Not configured",
            "status": "neutral",
            "portal": "neutral",
        })
    return rows


def overview(d, is_demo, mode_label, query=""):
    org = d["organization"]
    oname = str(org.get("name") or "Your organization").strip()
    tasks, pols = d["tasks"], d["policies"]
    ctrls, risks, vends = d["controls"], d["risks"], d["vendors"]
    devs, people = d["devices"], d["people"]
    trust = d["trust"]
    turl = trust_url(trust)
    thost = trust_host_label(trust)
    portal_on = bool(trust.get("enabled"))

    app_tasks = [t for t in tasks if st(t) != "not_relevant"]
    done_tasks = [t for t in app_tasks if st(t) == "done"]
    prog_tasks = [t for t in app_tasks if st(t) == "in_progress"]
    not_started = max(0, len(app_tasks) - len(done_tasks) - len(prog_tasks))
    ready = pct(len(done_tasks), len(app_tasks))

    pub_pols = [p for p in pols if st(p) in ("published", "approved", "active")]
    hi_risks = [r for r in risks if str(r.get("impact") or "").lower() in ("major", "severe")]
    pending_risks = [r for r in risks if st(r) == "pending"]
    enc_devs = [x for x in devs if x.get("disk_encryption_enabled") is True]
    ontrust_ctrls = sum(1 for c in ctrls if c.get("showOnTrustPortal"))
    ontrust_vends = sum(1 for v in vends if v.get("showOnTrustPortal"))
    fw_rows = build_frameworks(d)

    soc2_t1_label = fw_status_label(bool(trust.get("soc2type1")), trust.get("soc2type1Status"))
    summary_text = (
        "%s compliance snapshot (%s): %d%% task readiness (%d/%d done), %d/%d policies published, "
        "%d/%d devices encrypted, %d/%d controls public. SOC 2 Type 1: %s. Trust Center: %s"
        % (
            oname,
            "SAMPLE" if is_demo else "live",
            ready,
            len(done_tasks),
            len(app_tasks),
            len(pub_pols),
            len(pols),
            len(enc_devs),
            len(devs),
            ontrust_ctrls,
            len(ctrls),
            soc2_t1_label,
            turl,
        )
    )

    nxt = []
    if len(pub_pols) < len(pols):
        nxt.append({
            "tone": "warn",
            "action": "Publish %d draft policies (%d of %d live)" % (len(pols) - len(pub_pols), len(pub_pols), len(pols)),
            "area": "Policies",
        })
    if devs and len(enc_devs) < len(devs):
        nxt.append({
            "tone": "error",
            "action": "Enable disk encryption on %d devices" % (len(devs) - len(enc_devs)),
            "area": "Devices",
        })
    if pending_risks:
        nxt.append({
            "tone": "warn" if len(hi_risks) == 0 else "error",
            "action": "Close or treat %d pending risks (%d high impact)" % (len(pending_risks), len(hi_risks)),
            "area": "Risks",
        })
    if not_started:
        nxt.append({
            "tone": "warn",
            "action": "Start %d unstarted compliance tasks" % not_started,
            "area": "Tasks",
        })
    if prog_tasks:
        nxt.append({
            "tone": "warn",
            "action": "Finish %d in-progress tasks" % len(prog_tasks),
            "area": "Tasks",
        })
    if ctrls and ontrust_ctrls == 0:
        nxt.append({
            "tone": "neutral",
            "action": "Publish selected controls to %s" % thost,
            "area": "Controls",
        })
    failed = d.get("_failed") if isinstance(d.get("_failed"), list) else []
    if failed:
        nxt.insert(0, {
            "tone": "warn",
            "action": "Partial data: failed to load %s" % ", ".join(str(x) for x in failed),
            "area": "API",
        })
    if not nxt:
        nxt.append({
            "tone": "ok",
            "action": "All tracked compliance checks look healthy",
            "area": "Posture",
        })

    def make_row(title, subtitle, url=APP_URL, copy_text=None, nav_view=None, nav_label=None):
        r = {
            "title": title,
            "subtitle": subtitle,
            "open_url": clean_url(url),
            "copy_text": copy_text or summary_text,
            "readiness_pct": ready,
        }
        if nav_view:
            r["id"] = "nav-" + nav_view
            r["nav"] = {"view": nav_view}
        return r

    list_rows = [
        make_row(
            "%s%s" % (oname, " (SAMPLE)" if is_demo else ""),
            "%s · %d%% ready" % (mode_label, ready),
            url=APP_URL,
            copy_text=summary_text,
        ),
        make_row(
            "Trust Portal · %s" % ("Live" if portal_on else "Off"),
            "%s · %d controls, %d vendors" % (thost, ontrust_ctrls, ontrust_vends),
            url=turl,
            copy_text=turl,
        ),
        make_row(
            "Tasks · %d of %d done" % (len(done_tasks), len(app_tasks)),
            "%d in progress · %d not started" % (len(prog_tasks), not_started),
            nav_view="tasks",
            nav_label="Tasks",
        ),
        make_row(
            "Policies · %d of %d published" % (len(pub_pols), len(pols)),
            counts(pols, st),
            nav_view="policies",
            nav_label="Policies",
        ),
        make_row(
            "Controls · %d" % len(ctrls),
            "%d on trust portal" % ontrust_ctrls,
            nav_view="controls",
            nav_label="Controls",
        ),
        make_row(
            "Risks · %d" % len(risks),
            "%d high impact · %d pending" % (len(hi_risks), len(pending_risks)),
            nav_view="risks",
            nav_label="Risks",
        ),
        make_row(
            "Vendors · %d" % len(vends),
            "%d on trust portal · %s" % (ontrust_vends, counts(vends, st)),
            nav_view="vendors",
            nav_label="Vendors",
        ),
        make_row(
            "Devices · %d" % len(devs),
            "%d of %d disk encrypted" % (len(enc_devs), len(devs)),
            nav_view="devices",
            nav_label="Devices",
        ),
        make_row(
            "People · %d" % len(people),
            counts(people, lambda p: p.get("role")),
            nav_view="people",
            nav_label="People",
        ),
    ]

    if query:
        q = query.lower()
        filtered = [r for r in list_rows if q in r["title"].lower() or q in r["subtitle"].lower()]
        if filtered:
            list_rows = filtered

    badge_mode = "SAMPLE" if is_demo else "LIVE"
    tiles = [
        {
            "title": "Tasks",
            "set": "tiles",
            "kpi_visual": "ring",
            "kpi_label": "Tasks",
            "kpi_value": len(done_tasks),
            "kpi_max": len(app_tasks) or 1,
            "kpi_note": "%d open" % (len(app_tasks) - len(done_tasks)),
            "kpi_badge": badge_mode if is_demo else ("OK" if len(done_tasks) == len(app_tasks) else "OPEN"),
            "kpi_foot": "%d not relevant" % (len(tasks) - len(app_tasks)),
        },
        {
            "title": "Policies",
            "set": "tiles",
            "kpi_visual": "ring",
            "kpi_label": "Policies",
            "kpi_value": len(pub_pols),
            "kpi_max": len(pols) or 1,
            "kpi_note": "%d draft" % (len(pols) - len(pub_pols)),
            "kpi_badge": "OK" if len(pub_pols) == len(pols) and pols else "DRAFT",
            "kpi_foot": latest(pols),
        },
        {
            "title": "Devices",
            "set": "tiles",
            "kpi_visual": "bullet",
            "kpi_label": "Devices",
            "kpi_value": len(enc_devs),
            "kpi_max": len(devs) or 1,
            "target": len(devs) or 1,
            "kpi_note": "disk encrypted",
            "kpi_badge": "OK" if len(enc_devs) == len(devs) and devs else "ACTION",
            "kpi_foot": counts(devs, lambda x: x.get("platform")),
        },
        {
            "title": "Pending risks",
            "set": "tiles",
            "kpi_visual": "number",
            "kpi_label": "Pending risks",
            "kpi_value": len(pending_risks),
            "kpi_note": "%d high impact" % len(hi_risks),
            "kpi_badge": "CLEAR" if not pending_risks else "REVIEW",
            "kpi_foot": "%d total" % len(risks),
        },
        {
            "title": "Public controls",
            "set": "tiles",
            "kpi_visual": "ring",
            "kpi_label": "Public controls",
            "kpi_value": ontrust_ctrls,
            "kpi_max": len(ctrls) or 1,
            "kpi_note": "on trust portal",
            "kpi_badge": "LIVE" if ontrust_ctrls else "HELD",
            "kpi_foot": "%d total" % len(ctrls),
        },
        {
            "title": "Trust Center",
            "set": "tiles",
            "kpi_visual": "ring",
            "kpi_label": "Trust Center",
            "kpi_value": 1 if portal_on else 0,
            "kpi_max": 1,
            "kpi_note": thost,
            "kpi_badge": "VERIFIED" if trust.get("domainVerified") else ("SAMPLE" if is_demo else ("LIVE" if portal_on else "OFF")),
            "kpi_foot": "%d vendors shown" % ontrust_vends,
        },
    ]

    fw_tagged = [dict(r, title=r["framework"], set="fw_table") for r in fw_rows]
    next_tagged = [dict(r, title=short(r["action"], 80), set="next_up") for r in nxt]
    inv = [
        {"title": "Tasks", "set": "inventory", "label": "Tasks", "value": len(app_tasks)},
        {"title": "Policies", "set": "inventory", "label": "Policies", "value": len(pols)},
        {"title": "Controls", "set": "inventory", "label": "Controls", "value": len(ctrls)},
        {"title": "Risks", "set": "inventory", "label": "Risks", "value": len(risks)},
        {"title": "Vendors", "set": "inventory", "label": "Vendors", "value": len(vends)},
        {"title": "Devices", "set": "inventory", "label": "Devices", "value": len(devs)},
        {"title": "People", "set": "inventory", "label": "People", "value": len(people)},
    ]

    return list_rows + tiles + fw_tagged + next_tagged + inv


def filter_items(items, query, key_fn):
    if not query:
        return items
    q = query.lower()
    return [x for x in items if q in key_fn(x).lower()]


def back_row(label, subtitle):
    return {
        "id": "nav-overview",
        "title": "Back to overview",
        "subtitle": "%s · %s" % (label, subtitle),
        "open_url": APP_URL,
        "copy_text": label,
        "nav": {"view": "overview"},
    }


def detail_view(d, view, is_demo, query=""):
    badge = "SAMPLE" if is_demo else "LIVE"
    rows = []
    tiles = []
    tbl = []
    extra = []

    if view == "controls":
        items = filter_items(d["controls"], query, lambda c: nm(c) + " " + ("public" if c.get("showOnTrustPortal") else "private"))
        public_n = sum(1 for c in items if c.get("showOnTrustPortal"))
        tiles = [
            {"title": "Public controls", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Public controls", "kpi_value": public_n, "kpi_max": len(items) or 1, "kpi_note": "on trust portal", "kpi_badge": badge},
            {"title": "Total controls", "set": "tiles", "kpi_visual": "number", "kpi_label": "Total controls", "kpi_value": len(items), "kpi_note": "non-archived", "kpi_badge": "OK"},
        ]
        for i, c in enumerate(items):
            rid = "item-controls-%d" % i
            pub = bool(c.get("showOnTrustPortal"))
            ov = "Override" if c.get("isOverridden") else "Default"
            txt = "%s (%s)" % (nm(c), "Public" if pub else "Hidden")
            rows.append({"id": rid, "title": nm(c), "subtitle": "%s · %s" % ("Public" if pub else "Hidden", ov), "open_url": APP_URL, "copy_text": txt})
            tbl.append({"id": rid, "title": short(nm(c), 42), "set": "rows_tbl", "name": short(nm(c), 42), "portal_label": "Public" if pub else "Hidden", "portal": "ok" if pub else "neutral", "state": ov})

    elif view == "devices":
        items = filter_items(d["devices"], query, lambda x: nm(x) + " " + str(x.get("platform") or ""))
        enc_n = sum(1 for x in items if x.get("disk_encryption_enabled") is True)
        tiles = [
            {"title": "Disk encrypted", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Disk encrypted", "kpi_value": enc_n, "kpi_max": len(items) or 1, "kpi_note": "of %d devices" % len(items), "kpi_badge": "OK" if enc_n == len(items) and items else "ACTION"},
            {"title": "Devices", "set": "tiles", "kpi_visual": "number", "kpi_label": "Devices", "kpi_value": len(items), "kpi_note": counts(items, lambda x: x.get("platform")), "kpi_badge": badge},
        ]
        for i, x in enumerate(items):
            rid = "item-devices-%d" % i
            enc = x.get("disk_encryption_enabled") is True
            posture = "ok" if enc else "error"
            plat = human(x.get("platform") or "unknown").title()
            txt = "%s (%s): %s" % (nm(x), plat, "Encrypted" if enc else "Unencrypted")
            rows.append({"id": rid, "title": nm(x), "subtitle": "%s · %s" % (plat, "Encrypted" if enc else "Unencrypted"), "open_url": APP_URL, "copy_text": txt})
            tbl.append({"id": rid, "title": short(nm(x), 36), "set": "rows_tbl", "name": short(nm(x), 36), "platform": plat, "encryption": "ok" if enc else "error", "state": posture})

    elif view == "people":
        items = filter_items(d["people"], query, lambda p: nm(p, "Unnamed member") + " " + str(p.get("role") or "") + " " + person_email(p))
        active_n = sum(1 for p in items if p.get("isActive", True) and not p.get("deactivated"))
        tiles = [
            {"title": "People", "set": "tiles", "kpi_visual": "number", "kpi_label": "People", "kpi_value": len(items), "kpi_note": "%d active" % active_n, "kpi_badge": badge},
            {"title": "Auditors", "set": "tiles", "kpi_visual": "number", "kpi_label": "Auditors", "kpi_value": sum(1 for p in items if "auditor" in str(p.get("role") or "").lower()), "kpi_note": "external access", "kpi_badge": "SCOPED"},
        ]
        for i, p in enumerate(items):
            rid = "item-people-%d" % i
            name = nm(p, "Unnamed member")
            email = person_email(p)
            role = str(p.get("role") or "member")
            active = bool(p.get("isActive", True) and not p.get("deactivated"))
            sub = " · ".join(x for x in (role, email if email and email != name else "", "Active" if active else "Inactive") if x)
            txt = " · ".join(x for x in (name, email if email and email != name else "", role) if x)
            rows.append({"id": rid, "title": name, "subtitle": sub, "open_url": APP_URL, "copy_text": txt})
            tbl.append({"id": rid, "title": short(name, 36), "set": "rows_tbl", "name": short(name, 36), "role": short(role, 26), "state": "ok" if active else "neutral"})

    elif view == "policies":
        items = filter_items(d["policies"], query, lambda p: nm(p) + " " + st(p))
        pub_n = sum(1 for p in items if st(p) in ("published", "approved", "active"))
        tiles = [
            {"title": "Published", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Published", "kpi_value": pub_n, "kpi_max": len(items) or 1, "kpi_note": "%d draft" % (len(items) - pub_n), "kpi_badge": "OK" if pub_n == len(items) and items else "DRAFT"},
            {"title": "Total policies", "set": "tiles", "kpi_visual": "number", "kpi_label": "Total policies", "kpi_value": len(items), "kpi_note": counts(items, lambda p: p.get("frequency")), "kpi_badge": badge},
        ]
        for i, p in enumerate(items):
            rid = "item-policies-%d" % i
            s_raw = st(p)
            tone = "ok" if s_raw in ("published", "approved", "active") else "warn"
            pub_date = str(p.get("lastPublishedAt") or p.get("updatedAt") or "-")[:10]
            cadence = human(p.get("frequency") or "annual").title()
            txt = "%s (%s)" % (nm(p), human(s_raw))
            rows.append({"id": rid, "title": nm(p), "subtitle": "%s · %s" % (human(s_raw).title(), cadence), "open_url": APP_URL, "copy_text": txt})
            tbl.append({"id": rid, "title": short(nm(p), 36), "set": "rows_tbl", "name": short(nm(p), 36), "state": tone, "cadence": cadence, "published": pub_date})

    elif view == "risks":
        items = filter_items(d["risks"], query, lambda r: nm(r) + " " + str(r.get("category") or "") + " " + st(r))
        items = sorted(items, key=lambda r: (str(r.get("impact") or "").lower() not in ("severe", "major"), st(r) != "pending", nm(r).lower()))
        imp_counts = collections.Counter(human(r.get("impact") or "unknown").title() for r in items)
        for label, count in imp_counts.most_common():
            extra.append({"title": label, "set": "risk_donut", "label": label, "value": count})
        if not extra:
            extra.append({"title": "None", "set": "risk_donut", "label": "None", "value": 1})
        for i, r in enumerate(items):
            rid = "item-risks-%d" % i
            imp = str(r.get("impact") or "").lower()
            res = str(r.get("residualImpact") or "").lower()
            s_raw = st(r)
            imp_tone = "error" if imp in ("severe", "major") else ("warn" if imp == "moderate" else "neutral")
            res_tone = "error" if res in ("severe", "major") else ("warn" if res == "moderate" else "ok")
            st_tone = "ok" if s_raw == "closed" else ("warn" if s_raw in ("pending", "open") else "neutral")
            txt = "%s (%s impact, residual %s, %s)" % (nm(r), human(imp), human(res), human(s_raw))
            rows.append({"id": rid, "title": nm(r), "subtitle": "%s · %s · %s" % (human(r.get("category")), human(imp), human(s_raw)), "open_url": APP_URL, "copy_text": txt})
            tbl.append({"id": rid, "title": short(nm(r), 34), "set": "rows_tbl", "name": short(nm(r), 34), "impact": imp_tone, "residual": res_tone, "state": st_tone})

    elif view == "tasks":
        items = filter_items(d["tasks"], query, lambda t: nm(t) + " " + st(t))
        items = sorted(items, key=lambda t: ({"in_progress": 0, "not_started": 1, "done": 2, "not_relevant": 3}.get(st(t), 1), nm(t).lower()))
        app_n = sum(1 for t in items if st(t) != "not_relevant")
        done_n = sum(1 for t in items if st(t) == "done")
        tiles = [
            {"title": "Tasks done", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Tasks done", "kpi_value": done_n, "kpi_max": app_n or 1, "kpi_note": "%d open" % (app_n - done_n), "kpi_badge": "OK" if done_n == app_n and app_n else "OPEN"},
            {"title": "Applicable", "set": "tiles", "kpi_visual": "number", "kpi_label": "Applicable", "kpi_value": app_n, "kpi_note": "%d not relevant" % (len(items) - app_n), "kpi_badge": badge},
        ]
        for i, t in enumerate(items):
            rid = "item-tasks-%d" % i
            s_raw = st(t)
            tone = "ok" if s_raw == "done" else ("neutral" if s_raw == "not_relevant" else "warn")
            upd = str(t.get("updatedAt") or "-")[:10]
            txt = "%s (%s)" % (nm(t), human(s_raw))
            rows.append({"id": rid, "title": nm(t), "subtitle": "%s · %s" % (human(s_raw).title(), upd), "open_url": APP_URL, "copy_text": txt})
            tbl.append({"id": rid, "title": short(nm(t), 38), "set": "rows_tbl", "name": short(nm(t), 38), "state": tone, "updated": upd})

    elif view == "vendors":
        items = filter_items(d["vendors"], query, lambda v: nm(v) + " " + str(v.get("category") or ""))
        assessed_n = sum(1 for v in items if st(v) in ("assessed", "approved", "done", "reviewed") or not st(v))
        public_n = sum(1 for v in items if v.get("showOnTrustPortal"))
        tiles = [
            {"title": "Assessed", "set": "tiles", "kpi_visual": "ring", "kpi_label": "Assessed", "kpi_value": assessed_n, "kpi_max": len(items) or 1, "kpi_note": "of %d vendors" % len(items), "kpi_badge": badge},
            {"title": "Public vendors", "set": "tiles", "kpi_visual": "number", "kpi_label": "Public vendors", "kpi_value": public_n, "kpi_note": "on trust portal", "kpi_badge": "LIVE" if public_n else "HELD"},
        ]
        for i, v in enumerate(items):
            rid = "item-vendors-%d" % i
            pub = bool(v.get("showOnTrustPortal"))
            s_raw = st(v) or "assessed"
            vurl = clean_url(v.get("website") or APP_URL)
            cat = human(v.get("category") or "saas").title()
            txt = "%s (%s): %s" % (nm(v), cat, vurl)
            rows.append({"id": rid, "title": nm(v), "subtitle": "%s · %s" % (cat, "Public" if pub else human(s_raw).title()), "open_url": vurl, "copy_text": txt})
            tbl.append({"id": rid, "title": short(nm(v), 34), "set": "rows_tbl", "name": short(nm(v), 34), "category": short(cat, 18), "state": "ok" if s_raw in ("assessed", "approved", "done", "reviewed") else "warn", "portal": "ok" if pub else "neutral"})

    head = [back_row(view.title(), "%d items" % len(rows))]
    if not rows:
        rows = [{"id": "nav-overview-empty", "title": "No matching %s" % view, "subtitle": query or "Empty", "open_url": APP_URL, "copy_text": view, "nav": {"view": "overview"}}]
    if not tbl:
        empty_row = {"title": "No matching %s" % view, "set": "rows_tbl", "name": "No matching %s" % view}
        if view == "controls":
            empty_row.update({"portal_label": "-", "portal": "neutral", "state": "-"})
        elif view == "devices":
            empty_row.update({"platform": "-", "encryption": "neutral", "state": "neutral"})
        elif view == "people":
            empty_row.update({"role": "-", "state": "neutral"})
        elif view == "policies":
            empty_row.update({"state": "neutral", "cadence": "-", "published": "-"})
        elif view == "risks":
            empty_row.update({"impact": "neutral", "residual": "neutral", "state": "neutral"})
        elif view == "tasks":
            empty_row.update({"state": "neutral", "updated": "-"})
        elif view == "vendors":
            empty_row.update({"category": "-", "state": "neutral", "portal": "neutral"})
        tbl = [empty_row]

    return head + rows[:60] + tiles + extra + tbl[:60]


def main():
    raw_view = (sys.argv[1] if len(sys.argv) > 1 else "overview").strip().lower()
    raw_arg = (sys.argv[2] if len(sys.argv) > 2 else "").strip()
    if raw_arg == "-":
        raw_arg = ""

    if raw_view in VIEWS:
        view, query = raw_view, raw_arg
    else:
        view, query = "overview", (raw_view + " " + raw_arg).strip()

    data, is_demo, mode_label = load()
    if view == "overview":
        emit(overview(data, is_demo, mode_label, query))
    else:
        emit(detail_view(data, view, is_demo, query))


if __name__ == "__main__":
    main()
