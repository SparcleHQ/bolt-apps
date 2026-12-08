#!/usr/bin/env python3
"""=pkg-radar <[npm:|pypi:|cargo:]package | demo>: live registry version + OSV.dev CVE advisories."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "pkg-radar"


class PkgRadarApp(object):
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

    def http_json(self, url, deadline, post_body=None):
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

        data = json.dumps(post_body).encode("utf-8") if post_body is not None else None
        hdrs = {"User-Agent": self.cfg["api"]["user_agent"], "Accept": "application/json"}
        if data is not None:
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
        tmo = max(1.5, min(float(self.cfg["api"]["call_timeout_s"]), deadline - time.time()))
        try:
            with urllib.request.build_opener(_SH).open(req, timeout=tmo) as resp:
                raw = resp.read(int(self.cfg["api"]["max_bytes"]) + 1)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise kit.Fail("net", "HTTP %d" % e.code)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raise kit.Fail("net", "too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def probe_eco(self, eco, pkg, deadline):
        qpkg = urllib.parse.quote(pkg, safe="")
        osv_map = {"npm": "npm", "pypi": "PyPI", "cargo": "crates.io"}
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            if eco == "npm":
                f_meta = ex.submit(self.http_json, "https://registry.npmjs.org/%s/latest" % urllib.parse.quote(pkg, safe="@/"), deadline)
            elif eco == "pypi":
                f_meta = ex.submit(self.http_json, "https://pypi.org/pypi/%s/json" % qpkg, deadline)
            else:
                f_meta = ex.submit(self.http_json, "https://crates.io/api/v1/crates/%s" % qpkg, deadline)
            f_osv = ex.submit(self.http_json, "https://api.osv.dev/v1/query", deadline, {"package": {"name": pkg, "ecosystem": osv_map[eco]}})
            try:
                meta = f_meta.result()
            except Exception:
                meta = None
            if not meta:
                return None
            try:
                osv = f_osv.result() or {}
            except Exception:
                osv = {}
        vulns = osv.get("vulns") or []
        if eco == "npm":
            lic = meta.get("license")
            lic_s = lic.get("type", "-") if isinstance(lic, dict) else str(lic or "-")
            return {"pkg": meta.get("name", pkg), "eco": "npm", "ver": meta.get("version", "-"), "license": lic_s, "desc": meta.get("description", ""), "install": "npm i " + pkg, "url": "https://www.npmjs.com/package/" + qpkg, "vulns": vulns}
        if eco == "pypi":
            info = meta.get("info") or {}
            return {"pkg": info.get("name", pkg), "eco": "pypi", "ver": info.get("version", "-"), "license": (info.get("license") or "See PyPI")[:40], "desc": info.get("summary", ""), "install": "pip install " + pkg, "url": "https://pypi.org/project/" + qpkg, "vulns": vulns}
        cr = meta.get("crate") or {}
        if not cr:
            return None
        return {"pkg": cr.get("id", pkg), "eco": "crates.io", "ver": cr.get("max_stable_version") or cr.get("newest_version") or "-", "license": "-", "desc": cr.get("description", ""), "install": "cargo add " + pkg, "url": "https://crates.io/crates/" + qpkg, "vulns": vulns}

    def row_for_pkg(self, p):
        vulns = p.get("vulns") or []
        n_v = len(vulns)
        adv_lines = []
        for v in vulns[:5]:
            vid = v.get("id", "OSV")
            summ = (v.get("summary") or v.get("details") or "Security advisory")[:140]
            adv_lines.append("- **%s:** %s" % (vid, summ))
        adv_md = "\n".join(adv_lines) if adv_lines else "- No known OSV vulnerabilities recorded for this package."
        md = "**Install:** `%s`\n\n%s\n\n**OSV Advisories (%d):**\n%s\n\nRegistry: [%s](%s)" % (p["install"], p.get("desc") or "No description", n_v, adv_md, p["eco"], p["url"])
        meta_bar = "License %s | %d OSV CVEs | %s" % (p["license"], n_v, p["install"])
        return kit.safe_row(
            "%s (%s@%s)" % (p["pkg"], p["eco"], p["ver"]),
            "%d OSV advisories - license %s" % (n_v, p["license"]),
            icon="ShieldAlert" if n_v else "Layers",
            badge="%d CVE" % n_v if n_v else "CLEAN",
            open_url=p["url"],
            copy_raw=p["install"],
            body=md,
            pkg=p["pkg"],
            eco=p["eco"],
            version=str(p["ver"]),
            license=str(p["license"]),
            cves=str(n_v),
            install=p["install"],
            meta_bar=meta_bar,
        )

    def gather_live(self, query):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        eco_only = None
        pkg = query.strip()
        for prefix, eco in (("npm:", "npm"), ("pypi:", "pypi"), ("cargo:", "cargo")):
            if pkg.lower().startswith(prefix):
                eco_only, pkg = eco, pkg[len(prefix):].strip()
                break
        ecos = [eco_only] if eco_only else ["npm", "pypi", "cargo"]
        cache = kit.Cache(APP_ID + "-pkg", 180, shape=lambda x: isinstance(x, list))
        ck = "%s:%s" % (",".join(ecos), pkg.lower())
        hit = cache.get(ck)
        if hit is not None:
            return hit
        found = []
        with cf.ThreadPoolExecutor(max_workers=3) as ex:
            futs = [ex.submit(self.probe_eco, e, pkg, deadline) for e in ecos]
            for fut in futs:
                try:
                    res = fut.result()
                    if res:
                        found.append(res)
                except Exception:
                    pass
        if found:
            cache.put(ck, found)
        return found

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
            'placeholder_examples: ["fastapi", "npm:react", "cargo:tokio", "demo"]',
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
            "    kind: markdown",
            "    mode: selected_row",
            "    bind:",
            '      title: "{{row.pkg}} ({{row.eco}}@{{row.version}})"',
            '      subtitle: "{{row.meta_bar}}"',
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
        if not query:
            kit.emit([kit.row("Type a package name to inspect", "Try fastapi, npm:react, pypi:requests, cargo:serde, or demo", icon="Search", copy=False, open_url="https://osv.dev/", pkg="Package Radar", eco="all", version="-", license="-", cves="0", install="-", meta_bar="npm, PyPI, crates.io + OSV.dev CVEs", body="Look up latest version, license, and known OSV.dev CVEs.\n\n- Examples: `fastapi`, `npm:react`, `pypi:requests`, `cargo:tokio`, `demo`")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or query == "demo":
            fx = self.load_fixtures()
            hits = [p for p in fx["packages"] if query == "demo" or query.lower().split(":")[-1] in p["pkg"].lower()] or fx["packages"]
            kit.emit([self.row_for_pkg(p) for p in hits])
        found = self.gather_live(query)
        if not found:
            msg = 'Nothing matched "%s" on npm, PyPI, or crates.io' % query
            kit.emit([kit.row("Package not found", msg, icon="Search", copy=False, open_url="https://osv.dev/", pkg=query, eco="-", version="-", license="-", cves="0", install="-", meta_bar="No registry match", body=msg)])
        kit.emit([self.row_for_pkg(p) for p in found])


if __name__ == "__main__":
    kit.run_guarded(PkgRadarApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
