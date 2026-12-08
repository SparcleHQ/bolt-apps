#!/usr/bin/env python3
"""=edgar-fx <ticker|currency | demo>: live SEC EDGAR XBRL facts & Frankfurter ECB FX rates in json_tree."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "edgar-fx"
CURRENCIES = frozenset(("USD", "EUR", "GBP", "JPY", "INR", "CHF", "CAD", "AUD", "CNY", "SGD", "KRW", "BRL"))


class EdgarFxApp(object):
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

    def fetch_json(self, url, deadline, max_b=None):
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

        cap = int(max_b or self.cfg["api"]["max_bytes"])
        req = urllib.request.Request(url, headers={"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json"})
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - time.time()))
        try:
            with urllib.request.build_opener(_SH).open(req, timeout=tmo) as resp:
                raw = resp.read(cap + 1)
        except urllib.error.HTTPError as e:
            raise kit.Fail("net", "HTTP %d" % e.code)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > cap:
            raise kit.Fail("net", "too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def latest_fact(self, gaap, concepts, unit_pref):
        for c in concepts:
            units = (gaap.get(c) or {}).get("units") or {}
            for u in unit_pref:
                arr = units.get(u) or []
                annual = [x for x in arr if x.get("form") in ("10-K", "10-Q") and "val" in x]
                if annual:
                    annual.sort(key=lambda x: str(x.get("end", "")))
                    last = annual[-1]
                    return {"concept": c, "val": last.get("val"), "unit": u, "end": last.get("end"), "form": last.get("form")}
        return None

    def gather_live(self, q):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        up = q.upper().strip()
        is_ccy = up in CURRENCIES
        fx_base = up if is_ccy else "USD"
        fx_cache = kit.Cache(APP_ID + "-fx", 300, shape=lambda x: isinstance(x, dict))
        tk_cache = kit.Cache(APP_ID + "-tickers", 86400, shape=lambda x: isinstance(x, dict))

        fx_data = fx_cache.get(fx_base)
        tickers = None if is_ccy else tk_cache.get("all")
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            f_fx = None if fx_data else ex.submit(self.fetch_json, "https://api.frankfurter.app/latest?from=" + fx_base, deadline)
            f_tk = None if (is_ccy or tickers) else ex.submit(self.fetch_json, "https://www.sec.gov/files/company_tickers.json", deadline, 2500000)
            if f_fx:
                try:
                    fx_data = f_fx.result()
                    if isinstance(fx_data, dict):
                        fx_cache.put(fx_base, fx_data)
                except Exception:
                    fx_data = {}
            if f_tk:
                try:
                    raw_tk = f_tk.result() or {}
                    tickers = dict((str(v.get("ticker", "")).upper(), {"cik": str(v.get("cik_str", "")).zfill(10), "name": v.get("title", "")}) for v in raw_tk.values() if isinstance(v, dict))
                    tk_cache.put("all", tickers)
                except Exception:
                    tickers = {}

        if is_ccy:
            return {"mode": "fx", "base": fx_base, "fx": fx_data or {}}

        match = (tickers or {}).get(up)
        if not match:
            ql = q.lower()
            for tk, info in (tickers or {}).items():
                if ql in info["name"].lower():
                    up, match = tk, info
                    break
        if not match:
            return {"mode": "notfound", "query": q, "fx": fx_data or {}}

        facts_cache = kit.Cache(APP_ID + "-facts", 3600, shape=lambda x: isinstance(x, dict))
        summary = facts_cache.get(match["cik"])
        if summary is None:
            try:
                raw_f = self.fetch_json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % match["cik"], deadline, 18000000)
                gaap = (raw_f.get("facts") or {}).get("us-gaap") or {}
                summary = {
                    "ticker": up,
                    "entityName": raw_f.get("entityName") or match["name"],
                    "cik": match["cik"],
                    "revenue": self.latest_fact(gaap, ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"), ("USD",)),
                    "netIncome": self.latest_fact(gaap, ("NetIncomeLoss",), ("USD",)),
                    "operatingIncome": self.latest_fact(gaap, ("OperatingIncomeLoss",), ("USD",)),
                    "assets": self.latest_fact(gaap, ("Assets",), ("USD",)),
                    "cash": self.latest_fact(gaap, ("CashAndCashEquivalentsAtCarryingValue",), ("USD",)),
                    "epsDiluted": self.latest_fact(gaap, ("EarningsPerShareDiluted",), ("USD/shares",)),
                }
                facts_cache.put(match["cik"], summary)
            except Exception as e:
                summary = {"ticker": up, "entityName": match["name"], "cik": match["cik"], "error": str(e)}
        return {"mode": "edgar", "summary": summary, "fx": fx_data or {}}

    def build_rows(self, res):
        fx = res.get("fx") or {}
        fx_rates = fx.get("rates") or {}
        fx_date = fx.get("date", "-")
        if res["mode"] == "fx":
            base = res["base"]
            top = ", ".join("%s=%.4f" % (k, v) for k, v in list(fx_rates.items())[:5])
            return [kit.safe_row("%s ECB Foreign Exchange Rates" % base, "Date %s - %s" % (fx_date, top), icon="Landmark", badge="ECB FX", open_url="https://www.frankfurter.app/", copy_raw=top, data={"base": base, "date": fx_date, "rates": fx_rates})]
        if res["mode"] == "notfound":
            return [kit.row("Ticker not matched in SEC EDGAR", 'Try AAPL, MSFT, NVDA, EUR, or demo (searched "%s")' % res["query"], icon="Search", copy=False, data={"fx_usd": fx_rates})]

        s = res["summary"]
        rev = (s.get("revenue") or {}).get("val")
        ni = (s.get("netIncome") or {}).get("val")
        rev_s = ("$%.2fB" % (rev / 1e9)) if isinstance(rev, (int, float)) else "-"
        ni_s = ("$%.2fB" % (ni / 1e9)) if isinstance(ni, (int, float)) else "-"
        edgar_url = "https://www.sec.gov/edgar/browse/?CIK=" + str(s.get("cik", ""))
        return [
            kit.safe_row("%s - %s" % (s["ticker"], s["entityName"]), "Latest XBRL: Rev %s | Net Income %s" % (rev_s, ni_s), icon="Landmark", badge="SEC XBRL", open_url=edgar_url, copy_raw="%s CIK %s Rev %s Net %s" % (s["ticker"], s["cik"], rev_s, ni_s), data={"company": s, "usd_fx": {"date": fx_date, "rates": fx_rates}}),
            kit.safe_row("ECB USD Cross-Rates (%s)" % fx_date, "EUR=%.4f  GBP=%.4f  JPY=%.2f" % (fx_rates.get("EUR", 0), fx_rates.get("GBP", 0), fx_rates.get("JPY", 0)), icon="Coins", badge="FX", open_url="https://www.frankfurter.app/", copy_raw=json.dumps(fx_rates), data={"base": "USD", "date": fx_date, "rates": fx_rates}),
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
            'placeholder_examples: ["AAPL", "MSFT", "NVDA", "EUR", "demo"]',
            "emits: Generic",
            "args:",
            '  - { name: q1, from: "query.word(0)", default: "-" }',
            '  - { name: q2, from: "query.word(1)", default: "-" }',
            "bridge:",
            "  command:",
            '    macos: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} %s"' % (_SELF, words),
            '    linux: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} %s"' % (_SELF, words),
            "  parse: json",
            "  timeout_seconds: 20",
            "presentation:",
            "  widget: list",
            "  title_field: title",
            "  subtitle_field: subtitle",
            "  right_widget:",
            "    kind: json_tree",
            "    mode: selected_row",
            "    bind:",
            '      source: "data"',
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
            kit.emit([kit.row("Type a ticker or currency", "Try =edgar-fx AAPL, MSFT, NVDA, EUR, or demo", icon="Search", copy=False, data={"hint": "SEC EDGAR + ECB FX"})])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.build_rows(self.load_fixtures()))
        kit.emit(self.build_rows(self.gather_live(q)))


if __name__ == "__main__":
    kit.run_guarded(EdgarFxApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
