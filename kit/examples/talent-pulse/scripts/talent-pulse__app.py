#!/usr/bin/env python3
"""=talent-pulse <person or handle | demo>: live GitHub engineering + OpenAlex researcher lookup."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "talent-pulse"


class TalentPulseApp(object):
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

    def fetch_json(self, url, deadline, headers=None):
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

        hdrs = {"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json"}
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
            raise kit.Fail("net", "too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def gather_live(self, query):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        gh_sec = kit.get_secret(APP_ID, "GITHUB_TOKEN")
        gh_tok = (gh_sec.value or "") if gh_sec else ""
        gh_hdr = {"Authorization": "Bearer " + gh_tok} if gh_tok else {}
        eq = urllib.parse.quote(query, safe="")
        with cf.ThreadPoolExecutor(max_workers=3) as ex:
            fgh = ex.submit(self.fetch_json, "https://api.github.com/search/users?q=%s&per_page=5" % eq, deadline, gh_hdr)
            foa = ex.submit(self.fetch_json, "https://api.openalex.org/authors?search=%s&per-page=4" % eq, deadline)
            try:
                gh_users = (fgh.result() or {}).get("items") or []
            except Exception:
                gh_users = []
            try:
                oa_authors = (foa.result() or {}).get("results") or []
            except Exception:
                oa_authors = []
            if gh_tok:
                gh_users = kit.redact_tree(gh_users, [gh_tok])

        profiles = []
        if gh_users:
            with cf.ThreadPoolExecutor(max_workers=4) as ex:
                futs = [(u.get("login"), ex.submit(self.fetch_json, "https://api.github.com/users/" + urllib.parse.quote(u.get("login", ""), safe=""), deadline, gh_hdr)) for u in gh_users[:4] if u.get("login")]
                for login, fut in futs:
                    try:
                        p = fut.result()
                        if gh_tok:
                            p = kit.redact_tree(p, [gh_tok])
                        if isinstance(p, dict) and p.get("login"):
                            profiles.append(p)
                    except Exception:
                        pass
        return {"profiles": profiles, "authors": oa_authors}

    def build_rows(self, data):
        rows = []
        for p in (data.get("profiles") or []):
            name = p.get("name") or p.get("login")
            login = p.get("login", "")
            rows.append(kit.safe_row(
                "%s (@%s)" % (name, login),
                "GitHub - %s repos - %s followers - %s" % (p.get("public_repos", 0), p.get("followers", 0), p.get("location") or "-"),
                icon="User",
                badge="GITHUB",
                open_url=p.get("html_url") or ("https://github.com/" + login),
                copy_raw="%s (@%s) - %s" % (name, login, p.get("html_url") or ""),
                body="**Company / Org:** %s\n**Bio:** %s\n**Public Repos:** %s | **Followers:** %s | **Gists:** %s" % (p.get("company") or "-", p.get("bio") or "-", p.get("public_repos", 0), p.get("followers", 0), p.get("public_gists", 0)),
            ))
        for a in (data.get("authors") or []):
            aff = ", ".join(inst.get("display_name", "") for inst in (a.get("affiliations") or [])[:2] if isinstance(inst, dict) and inst.get("display_name")) or ((a.get("last_known_institutions") or [{}])[0].get("display_name") if a.get("last_known_institutions") else "-")
            ss = a.get("summary_stats") or {}
            rows.append(kit.safe_row(
                a.get("display_name") or "Researcher",
                "OpenAlex - %s works - %s citations - h-index %s" % (a.get("works_count", 0), a.get("cited_by_count", 0), ss.get("h_index", "-")),
                icon="BookOpen",
                badge="RESEARCH",
                open_url=a.get("id") or "https://openalex.org/",
                copy_raw="%s (OpenAlex %s, h-index %s)" % (a.get("display_name", ""), a.get("works_count", 0), ss.get("h_index", "-")),
                body="**Affiliation:** %s\n**Works:** %s | **Cited by:** %s | **h-index:** %s\n**OpenAlex ID:** %s" % (aff or "-", a.get("works_count", 0), a.get("cited_by_count", 0), ss.get("h_index", "-"), a.get("id", "")),
            ))
        if not rows:
            msg = "Try torvalds, karpathy, gvanrossum, or demo."
            return [kit.row("No developer or researcher profiles found", msg, icon="Search", copy=False, open_url="https://github.com/", body=msg)]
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
            'placeholder_examples: ["torvalds", "karpathy", "junegunn", "demo"]',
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
            kit.emit([kit.row("Type a name or GitHub handle", "Searches GitHub engineers and OpenAlex researchers (e.g. torvalds, junegunn, demo)", icon="Search", copy=False, open_url="https://github.com/", body="Look up open-source profiles on **GitHub** and academic citations / h-index on **OpenAlex**.\n\n- Examples: `torvalds`, `karpathy`, `junegunn`, `demo`\n- Optional key slot: `GITHUB_TOKEN` in `~/.config/talent-pulse/.env`.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.build_rows(self.load_fixtures()))
        kit.emit(self.build_rows(self.gather_live(q)))


if __name__ == "__main__":
    kit.run_guarded(TalentPulseApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
