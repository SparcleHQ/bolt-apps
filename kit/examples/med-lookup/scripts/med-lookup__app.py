#!/usr/bin/env python3
"""=med-lookup <drug | demo>: live openFDA drug labels, FAERS events & ClinicalTrials.gov v2."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "med-lookup"


class MedLookupApp(object):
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
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            raise kit.Fail("net", "HTTP %d" % e.code)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raise kit.Fail("net", "too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def gather_live(self, q):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        fda_sec = kit.get_secret(APP_ID, "OPENFDA_API_KEY")
        fda_key = (fda_sec.value or "") if fda_sec else ""
        key_q = ("api_key=" + urllib.parse.quote(fda_key, safe="") + "&") if fda_key else ""
        eq = urllib.parse.quote(q, safe="")
        lbl_url = 'https://api.fda.gov/drug/label.json?%ssearch=(openfda.generic_name:"%s"+openfda.brand_name:"%s")&limit=5' % (key_q, eq, eq)
        evt_url = 'https://api.fda.gov/drug/event.json?%ssearch=patient.drug.medicinalproduct:"%s"&count=patient.reaction.reactionmeddrapt.exact&limit=5' % (key_q, eq)
        tri_url = "https://clinicaltrials.gov/api/v2/studies?query.intr=%s&pageSize=5" % eq
        with cf.ThreadPoolExecutor(max_workers=3) as ex:
            fl, fe, ft = ex.submit(self.fetch_json, lbl_url, deadline), ex.submit(self.fetch_json, evt_url, deadline), ex.submit(self.fetch_json, tri_url, deadline)
            try:
                lbl = fl.result() or {}
            except Exception:
                lbl = {}
            try:
                evt = fe.result() or {}
            except Exception:
                evt = {}
            try:
                tri = ft.result() or {}
            except Exception:
                tri = {}
        if fda_key:
            lbl, evt = kit.redact_tree(lbl, [fda_key]), kit.redact_tree(evt, [fda_key])
        return {"query": q, "labels": lbl.get("results") or [], "events": evt.get("results") or [], "studies": tri.get("studies") or []}

    def build_rows(self, data):
        rows = []
        top_faers = ", ".join("%s (%d)" % (e.get("term", "?"), e.get("count", 0)) for e in (data.get("events") or [])[:5]) or "No FAERS signal summary"
        for lb in (data.get("labels") or [])[:5]:
            of = lb.get("openfda") or {}
            brand = ", ".join(of.get("brand_name") or []) or data["query"].title()
            gen = ", ".join(of.get("generic_name") or []) or data["query"].lower()
            route = ", ".join(of.get("route") or []) or "-"
            warn = " ".join(lb.get("boxed_warning") or lb.get("warnings") or ["No boxed warning field on this SPL entry."])[:480]
            ind = " ".join(lb.get("indications_and_usage") or ["See FDA SPL label."])[:520]
            dos = " ".join(lb.get("dosage_and_administration") or ["See prescriber label."])[:400]
            body = "**Generic:** `%s` | **Route:** `%s`\n\n**Warnings:** %s\n\n**Indications:** %s\n\n**Dosage:** %s\n\n**Top FAERS Reactions:** %s\n\n_Informational reference from openFDA; not medical advice._" % (gen, route, warn, ind, dos, top_faers)
            rows.append(kit.safe_row(
                "%s (%s)" % (brand, gen),
                "openFDA SPL label - %s" % route,
                icon="Activity",
                badge="OPENFDA",
                open_url="https://labels.fda.gov/",
                copy_raw="%s (%s): %s" % (brand, gen, ind[:200]),
                body=body,
            ))
        for st in (data.get("studies") or [])[:5]:
            ps = st.get("protocolSection") or {}
            idm = ps.get("identificationModule") or {}
            stm = ps.get("statusModule") or {}
            nct = idm.get("nctId", "NCT")
            title = idm.get("briefTitle", nct)
            status = stm.get("overallStatus", "-")
            rows.append(kit.safe_row(
                "%s - %s" % (nct, title[:90]),
                "ClinicalTrials.gov - %s" % status,
                icon="FlaskConical" if False else "Activity",
                badge=str(status)[:12],
                open_url="https://clinicaltrials.gov/study/" + urllib.parse.quote(nct, safe=""),
                copy_raw="%s: %s (%s)" % (nct, title, status),
                body="**Trial:** %s\n**Status:** %s\n**Top FAERS Signals for %s:** %s\n\n_Informational reference from ClinicalTrials.gov; not medical advice._" % (nct, status, data["query"], top_faers),
            ))
        if not rows:
            msg = 'Nothing returned for "%s". Try ibuprofen, metformin, or demo.' % data["query"]
            return [kit.row("No FDA labels or trials matched", msg, icon="Search", copy=False, open_url="https://labels.fda.gov/", body=msg)]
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
            'placeholder_examples: ["ibuprofen", "metformin", "atorvastatin", "demo"]',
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
            kit.emit([kit.row("Type a medication or active ingredient", "Fetches openFDA SPL labels, FAERS events & ClinicalTrials.gov (e.g. ibuprofen, metformin, demo)", icon="Search", copy=False, open_url="https://labels.fda.gov/", body="Live clinical monograph via **openFDA Drug Labels**, **FAERS Reactions**, and **ClinicalTrials.gov v2**.\n\n- Examples: `ibuprofen`, `metformin`, `atorvastatin`, `demo`\n- Optional key slot: `OPENFDA_API_KEY` in `~/.config/med-lookup/.env`.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.build_rows(self.load_fixtures()))
        kit.emit(self.build_rows(self.gather_live(q)))


if __name__ == "__main__":
    kit.run_guarded(MedLookupApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
