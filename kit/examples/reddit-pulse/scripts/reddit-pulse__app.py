#!/usr/bin/env python3
"""=reddit-pulse <topic | demo>: live Lemmy community search (+ optional REDDIT_ACCESS_TOKEN for Reddit OAuth)."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "reddit-pulse"


class RedditPulseApp(object):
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
        except urllib.error.HTTPError as e:
            raise kit.Fail("net", "HTTP %d" % e.code)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise kit.Fail("net", str(e)[:80])
        if len(raw) > int(self.cfg["api"]["max_bytes"]):
            raise kit.Fail("net", "too large")
        return json.loads(raw.decode("utf-8", "replace"))

    def gather_live(self, query):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        r_sec = kit.get_secret(APP_ID, "REDDIT_ACCESS_TOKEN")
        r_tok = (r_sec.value or "") if r_sec else ""
        cache = kit.Cache(APP_ID + "-threads", 90, shape=lambda x: isinstance(x, list))
        ck = "%s:%d" % (query.lower(), 1 if r_tok else 0)
        hit = cache.get(ck)
        if hit is not None:
            return hit, ""

        posts, errs = [], []
        lem_url = "https://lemmy.world/api/v3/search?q=%s&type_=Posts&limit=10" % urllib.parse.quote(query, safe="")
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            fl = ex.submit(self.fetch_json, lem_url, deadline)
            fr = None
            if r_tok:
                r_url = "https://oauth.reddit.com/search?q=%s&sort=relevance&limit=8" % urllib.parse.quote(query, safe="")
                fr = ex.submit(self.fetch_json, r_url, deadline, {"Authorization": "Bearer " + r_tok})
            try:
                ld = fl.result() or {}
                for it in (ld.get("posts") or []):
                    p = it.get("post") or {}
                    c = it.get("community") or {}
                    cr = it.get("creator") or {}
                    cn = it.get("counts") or {}
                    posts.append({
                        "src": "Lemmy",
                        "community": "c/%s" % (c.get("name") or "general"),
                        "author": cr.get("name") or "user",
                        "title": p.get("name") or "Untitled thread",
                        "score": int(cn.get("score") or 0),
                        "comments": int(cn.get("comments") or 0),
                        "published": str(p.get("published") or "")[:16],
                        "body": p.get("body") or p.get("url") or "",
                        "url": p.get("ap_id") or p.get("url") or "https://lemmy.world/",
                    })
            except Exception as e:
                errs.append("Lemmy: %s" % e)
            if fr:
                try:
                    rd = kit.redact_tree(fr.result() or {}, [r_tok])
                    for ch in ((rd.get("data") or {}).get("children") or []):
                        d = ch.get("data") or {}
                        posts.append({
                            "src": "Reddit",
                            "community": d.get("subreddit_name_prefixed") or "r/all",
                            "author": "u/%s" % (d.get("author") or "user"),
                            "title": d.get("title") or "Untitled",
                            "score": int(d.get("score") or 0),
                            "comments": int(d.get("num_comments") or 0),
                            "published": "",
                            "body": d.get("selftext") or d.get("url") or "",
                            "url": "https://www.reddit.com" + str(d.get("permalink") or ""),
                        })
                except Exception as e:
                    errs.append("Reddit: %s" % e)
        posts.sort(key=lambda x: x["score"] + x["comments"], reverse=True)
        if posts:
            cache.put(ck, posts)
        return posts, "; ".join(errs)

    def build_rows(self, posts, has_reddit):
        note = "Reddit OAuth active + Lemmy live." if has_reddit else "Lemmy live (optional: set REDDIT_ACCESS_TOKEN in ~/.config/reddit-pulse/.env to blend Reddit threads)."
        return [
            kit.safe_row(
                p["title"],
                "%s - %s - %d pts - %d comments" % (p["src"], p["community"], p["score"], p["comments"]),
                icon="MessageSquare",
                badge="%d PT" % p["score"],
                open_url=p["url"],
                copy_raw="%s - %s" % (p["title"], p["url"]),
                body="**%s** (%s) by `%s` | Score: %d | Comments: %d\n\n%s\n\n**Thread:** %s\n\n_%s_"
                     % (p["community"], p["src"], p["author"], p["score"], p["comments"], (p["body"] or "(Link post)")[:1800], p["url"], note),
            )
            for p in posts[:10]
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
            'title: "%s"' % app["title"].replace('"', '\\"'),
            "icon: %s" % app["icon"],
            'description: "%s"' % app["description"].replace('"', '\\"'),
            'placeholder_examples: ["python", "rust", "homelab", "demo"]',
            "emits: Generic",
            "args:",
            '  - { name: q1, from: "query.word(0)", default: "-" }',
            '  - { name: q2, from: "query.word(1)", default: "-" }',
            '  - { name: q3, from: "query.word(2)", default: "-" }',
            "bridge:",
            "  command:",
            '    macos: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} {{q3}} %s"' % (_SELF, words),
            '    linux: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} {{q3}} %s"' % (_SELF, words),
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
        r_sec = kit.get_secret(APP_ID, "REDDIT_ACCESS_TOKEN")
        has_r = bool(r_sec and r_sec.value)
        if not q:
            kit.emit([kit.row("Type a topic to search community threads", "Searches Lemmy live (plus optional REDDIT_ACCESS_TOKEN for Reddit OAuth)", icon="Search", copy=False, body="Try `=reddit-pulse python`, `=reddit-pulse rust`, or `=reddit-pulse demo`.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.build_rows(self.load_fixtures()["posts"], has_r))
        posts, err = self.gather_live(q)
        if not posts:
            msg = err or ('Nothing returned for "%s"' % q)
            kit.emit([kit.row("No community threads found", msg, icon="Search", copy=False, open_url="https://lemmy.world/", body=msg)])
        kit.emit(self.build_rows(posts, has_r))


if __name__ == "__main__":
    kit.run_guarded(RedditPulseApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
