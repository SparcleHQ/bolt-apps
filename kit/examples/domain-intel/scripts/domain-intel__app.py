#!/usr/bin/env python3
"""=domain-intel <domain | demo>: live DNS-over-HTTPS, RDAP registration & crt.sh TLS inspector."""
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
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FILE_WORDS = tuple(_PFX + w for w in ("config.json", "fixtures.json", "bolt_app_kit.py"))
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "domain-intel"


class DomainIntelApp(object):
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

    def normalize_domain(self, raw):
        s = re.sub(r"^https?://", "", raw.strip().lower()).split("/")[0].split(":")[0]
        if s and "." not in s and s != "demo":
            s += ".com"
        return s

    def fetch_json(self, url, deadline):
        hosts = tuple(self.cfg["hosts"])
        u = urllib.parse.urlparse(url)
        if u.scheme != "https" or u.port not in (None, 443) or u.hostname not in hosts:
            raise kit.Fail("net", "host not allowed")

        class _SH(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, h, newurl):
                nu = urllib.parse.urlparse(newurl)
                if nu.scheme != "https" or nu.port not in (None, 443) or nu.hostname not in hosts:
                    raise kit.Fail("net", "redirect blocked")
                return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, h, newurl)

        req = urllib.request.Request(url, headers={"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json, application/dns-json, application/rdap+json"})
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - time.time()))
        try:
            with urllib.request.build_opener(_SH).open(req, timeout=tmo) as resp:
                raw = resp.read(int(self.cfg["api"]["max_bytes"]) + 1)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raw = raw[: int(self.cfg["api"]["max_bytes"])]
        return json.loads(raw.decode("utf-8", "replace"))

    def doh(self, name, rtype, deadline):
        try:
            d = self.fetch_json("https://dns.google/resolve?name=%s&type=%s" % (urllib.parse.quote(name, safe=""), rtype), deadline)
            return [a.get("data", "") for a in (d.get("Answer") or [])]
        except Exception:
            return []

    def gather_live(self, dom):
        cache = kit.Cache(APP_ID + "-dom", 120, shape=lambda x: isinstance(x, dict))
        hit = cache.get(dom)
        if hit is not None:
            return hit
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        qdom = urllib.parse.quote(dom, safe="")
        with cf.ThreadPoolExecutor(max_workers=7) as ex:
            fa = ex.submit(self.doh, dom, "A", deadline)
            fmx = ex.submit(self.doh, dom, "MX", deadline)
            ftxt = ex.submit(self.doh, dom, "TXT", deadline)
            fns = ex.submit(self.doh, dom, "NS", deadline)
            fdm = ex.submit(self.doh, "_dmarc." + dom, "TXT", deadline)
            frdap = ex.submit(self.fetch_json, "https://rdap.org/domain/" + qdom, deadline)
            fcrt = ex.submit(self.fetch_json, "https://crt.sh/?q=%s&output=json" % qdom, deadline)
            a_rec, mx_rec, txt_rec, ns_rec, dm_rec = fa.result(), fmx.result(), ftxt.result(), fns.result(), fdm.result()
            try:
                rdap = frdap.result() or {}
            except Exception:
                rdap = {}
            try:
                crt = fcrt.result() or []
            except Exception:
                crt = []

        spf = next((t.strip('"') for t in txt_rec if "v=spf1" in t.lower()), "None found")
        dmarc = next((t.strip('"') for t in dm_rec if "v=dmarc1" in t.lower()), "None found")
        reg = "-"
        for ent in (rdap.get("entities") or []):
            if "registrar" in (ent.get("roles") or []):
                vc = ent.get("vcardArray") or []
                if len(vc) > 1:
                    for item in vc[1]:
                        if isinstance(item, list) and len(item) >= 4 and item[0] == "fn":
                            reg = str(item[3])
                            break
        exp = "-"
        for ev in (rdap.get("events") or []):
            if ev.get("eventAction") == "expiration":
                exp = str(ev.get("eventDate", ""))[:10]
        issuer = "-"
        cert_exp = "-"
        if isinstance(crt, list) and crt:
            c0 = crt[0]
            issuer = str(c0.get("issuer_name", "-")).split("CN=")[-1][:60]
            cert_exp = str(c0.get("not_after", "-"))[:10]

        res = {
            "domain": dom,
            "ipv4": ", ".join(a_rec[:4]) or "Unresolved",
            "registrar": reg,
            "expiry": exp,
            "issuer": issuer,
            "cert_exp": cert_exp,
            "ns": ", ".join(x.rstrip(".") for x in ns_rec[:3]) or "-",
            "mx": ", ".join(x.rstrip(".") for x in mx_rec[:3]) or "-",
            "spf": spf,
            "dmarc": dmarc,
            "cert_count": len(crt) if isinstance(crt, list) else 0,
        }
        cache.put(dom, res)
        return res

    def to_rows(self, info):
        dom = info["domain"]
        url = "https://" + dom
        reg_s = "%s (exp %s)" % (info["registrar"], info["expiry"]) if info["expiry"] != "-" else info["registrar"]
        tls_s = "%s (exp %s)" % (info["issuer"], info["cert_exp"]) if info["cert_exp"] != "-" else info["issuer"]
        base = dict(
            domain=dom,
            ipv4=info["ipv4"],
            registrar=reg_s,
            tls_cert=tls_s,
            ns=info["ns"],
            mx=info["mx"],
            spf=info["spf"],
            dmarc=info["dmarc"],
        )
        return [
            kit.safe_row(dom, "%s - %s" % (info["ipv4"], reg_s), icon="Shield", badge="DNS+RDAP", open_url=url, copy_raw="%s %s SPF=%s DMARC=%s" % (dom, info["ipv4"], info["spf"], info["dmarc"]), **base),
            kit.safe_row("TLS & CT Log (%d certs)" % info.get("cert_count", 0), tls_s, icon="Shield", badge="TLS", open_url="https://crt.sh/?q=" + urllib.parse.quote(dom, safe=""), copy_raw=tls_s, **base),
            kit.safe_row("Mail Posture (SPF / DMARC / MX)", info["mx"], icon="Shield", badge="MAIL", open_url=url, copy_raw="%s | %s" % (info["spf"], info["dmarc"]), **base),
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
            'placeholder_examples: ["github.com", "pypi.org", "crates.io", "demo"]',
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
            "    kind: detail",
            "    mode: selected_row",
            "    bind:",
            '      title: "{{row.domain}}"',
            '      subtitle: "{{row.registrar}}"',
            "      fields:",
            '        - { label: "IPv4", value: "{{row.ipv4}}", copy: true }',
            '        - { label: "Registrar", value: "{{row.registrar}}" }',
            '        - { label: "TLS Cert", value: "{{row.tls_cert}}" }',
            '        - { label: "NS", value: "{{row.ns}}", copy: true }',
            '        - { label: "MX", value: "{{row.mx}}", copy: true }',
            '        - { label: "SPF", value: "{{row.spf}}", copy: true }',
            '        - { label: "DMARC", value: "{{row.dmarc}}", copy: true }',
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
            kit.emit([kit.row("Type a domain to inspect", "Runs DNS-over-HTTPS, RDAP & crt.sh in parallel (e.g. github.com, pypi.org, demo)", icon="Search", copy=False, open_url="https://crt.sh/", domain="Domain Intel", ipv4="-", registrar="RDAP live", tls_cert="crt.sh CT log", ns="-", mx="-", spf="-", dmarc="-")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            fx = self.load_fixtures()
            kit.emit(self.to_rows(fx["sample"]))
        dom = self.normalize_domain(q)
        kit.emit(self.to_rows(self.gather_live(dom)))


if __name__ == "__main__":
    kit.run_guarded(DomainIntelApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
