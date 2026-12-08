#!/usr/bin/env python3
"""=account-intel <domain | demo>: DNS SaaS stack fingerprinting, RDAP, HN mentions (+ optional BRAVE_API_KEY)."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "account-intel"
SAAS_SIGNATURES = [
    ("Google Workspace", "aspmx.l.google.com", "google-site-verification="),
    ("Microsoft 365", "mail.protection.outlook.com", "ms="),
    ("Okta", "okta.com", ""),
    ("Cloudflare", "cloudflare", ""),
    ("AWS Route53", "awsdns-", ""),
    ("Salesforce", "salesforce", "_spf.salesforce.com"),
    ("HubSpot", "hubspot", ""),
    ("Zendesk", "zendesk", "mail.zendesk.com"),
    ("Atlassian", "atlassian-domain-verification=", ""),
    ("Stripe", "stripe-verification=", ""),
    ("SendGrid", "sendgrid", ""),
    ("Postmark", "pm.mtasv.net", ""),
    ("Intercom", "intercom", ""),
    ("Segment", "segment", ""),
]


class AccountIntelApp(object):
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

    def norm_domain(self, q):
        s = re.sub(r"^https?://", "", q.strip().lower()).split("/")[0].split(":")[0]
        if s and "." not in s:
            s += ".com"
        return s

    def fetch_json(self, url, deadline, headers=None):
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

        hdrs = {"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json, application/rdap+json"}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, headers=hdrs)
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - time.time()))
        try:
            with urllib.request.build_opener(_SH).open(req, timeout=tmo) as resp:
                raw = resp.read(int(self.cfg["api"]["max_bytes"]) + 1)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raw = raw[: int(self.cfg["api"]["max_bytes"])]
        return json.loads(raw.decode("utf-8", "replace"))

    def doh_vals(self, dom, rtype, deadline):
        try:
            d = self.fetch_json("https://dns.google/resolve?name=%s&type=%s" % (urllib.parse.quote(dom, safe=""), rtype), deadline)
            return [a.get("data", "") for a in (d.get("Answer") or [])]
        except Exception:
            return []

    def gather_live(self, q):
        dom = self.norm_domain(q)
        brand = dom.split(".")[0]
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        b_sec = kit.get_secret(APP_ID, "BRAVE_API_KEY")
        b_key = (b_sec.value or "") if b_sec else ""
        with cf.ThreadPoolExecutor(max_workers=6) as ex:
            ftxt = ex.submit(self.doh_vals, dom, "TXT", deadline)
            fmx = ex.submit(self.doh_vals, dom, "MX", deadline)
            fns = ex.submit(self.doh_vals, dom, "NS", deadline)
            frdap = ex.submit(self.fetch_json, "https://rdap.org/domain/" + urllib.parse.quote(dom, safe=""), deadline)
            fhn = ex.submit(self.fetch_json, "https://hn.algolia.com/api/v1/search?query=%s&tags=story&hitsPerPage=5" % urllib.parse.quote(brand, safe=""), deadline)
            fb = ex.submit(self.fetch_json, "https://api.search.brave.com/res/v1/web/search?q=%s&count=4" % urllib.parse.quote(dom, safe=""), deadline, {"X-Subscription-Token": b_key}) if b_key else None

            blob = " ".join(ftxt.result() + fmx.result() + fns.result()).lower()
            stack = [name for name, k1, k2 in SAAS_SIGNATURES if (k1 and k1 in blob) or (k2 and k2 in blob)]
            try:
                rdap = frdap.result() or {}
            except Exception:
                rdap = {}
            try:
                hn_hits = (fhn.result() or {}).get("hits") or []
            except Exception:
                hn_hits = []
            web_hits = []
            if fb:
                try:
                    bd = kit.redact_tree(fb.result() or {}, [b_key])
                    web_hits = ((bd.get("web") or {}).get("results")) or []
                except Exception:
                    web_hits = []

        created = "-"
        for ev in (rdap.get("events") or []):
            if ev.get("eventAction") == "registration":
                created = str(ev.get("eventDate", ""))[:10]
        return {"domain": dom, "brand": brand, "stack": stack, "created": created, "mx": fmx.result()[:3], "ns": fns.result()[:3], "hn": hn_hits, "web": web_hits, "has_brave": bool(b_key)}

    def to_rows(self, info):
        dom = info["domain"]
        stack_s = ", ".join(info["stack"]) or "No common DNS SaaS markers detected"
        hn_lines = "\n".join("- [%s](https://news.ycombinator.com/item?id=%s) (%s pts)" % (h.get("title", "Story")[:80], h.get("objectID", ""), h.get("points", 0)) for h in (info.get("hn") or [])[:5]) or "- No recent HN mentions"
        key_note = "Brave Web Search active." if info.get("has_brave") else "Optional key slot: set `BRAVE_API_KEY` in `~/.config/account-intel/.env` for web/news hits."
        rows = [
            kit.safe_row(
                "%s - Account Dossier" % dom,
                "%d SaaS tools fingerprinted - reg %s" % (len(info["stack"]), info["created"]),
                icon="building-2",
                badge="%d TOOLS" % len(info["stack"]),
                open_url="https://" + dom,
                copy_raw="%s stack: %s (reg %s)" % (dom, stack_s, info["created"]),
                body="**Detected Tech & SaaS Stack (via DNS TXT/MX/NS):** %s\n**Domain Registered:** `%s`\n**NS:** `%s`\n**MX:** `%s`\n\n**Recent Hacker News Mentions:**\n%s\n\n_%s_" % (stack_s, info["created"], ", ".join(info.get("ns") or ["-"]), ", ".join(info.get("mx") or ["-"]), hn_lines, key_note),
            )
        ]
        for h in (info.get("hn") or [])[:5]:
            rows.append(kit.safe_row(
                h.get("title") or "HN Mention",
                "HN story - %s pts - %s comments" % (h.get("points", 0), h.get("num_comments", 0)),
                icon="TrendingUp",
                badge="%s PTS" % h.get("points", 0),
                open_url="https://news.ycombinator.com/item?id=" + str(h.get("objectID", "")),
                copy_raw=h.get("url") or ("https://news.ycombinator.com/item?id=" + str(h.get("objectID", ""))),
                body="Discussed by `%s` on `%s`\n\nArticle: %s" % (h.get("author", "-"), str(h.get("created_at", ""))[:10], h.get("url") or "-"),
            ))
        for w in (info.get("web") or [])[:4]:
            rows.append(kit.safe_row(w.get("title") or dom, w.get("url") or "", icon="Globe", badge="WEB", open_url=w.get("url") or "", copy_raw=w.get("url") or "", body=w.get("description") or ""))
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
            'placeholder_examples: ["github.com", "vercel.com", "acme.example.com", "demo"]',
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
            "    kind: entity_preview",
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
            kit.emit([kit.row("Type a company or domain", "Fingerprints DNS SaaS stack, RDAP registration & HN mentions (e.g. github.com, demo)", icon="Search", copy=False, open_url="https://news.ycombinator.com/", body="Live GTM account dossier using Google DNS-over-HTTPS (TXT/MX/NS), RDAP registration dates, and HN Algolia mentions.\n\n- Examples: `github.com`, `vercel.com`, `acme.example.com`, `demo`\n- Optional key slot: `BRAVE_API_KEY` in `~/.config/account-intel/.env`.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.to_rows(self.load_fixtures()["account"]))
        kit.emit(self.to_rows(self.gather_live(q)))


if __name__ == "__main__":
    kit.run_guarded(AccountIntelApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
