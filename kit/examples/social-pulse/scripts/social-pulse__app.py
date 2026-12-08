#!/usr/bin/env python3
"""=social-pulse <topic | demo>: live Bluesky public post search (+ optional X_BEARER_TOKEN for X API v2)."""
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "social-pulse"


class SocialPulseApp(object):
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
        x_sec = kit.get_secret(APP_ID, "X_BEARER_TOKEN")
        x_tok = (x_sec.value or "") if x_sec else ""
        cache = kit.Cache(APP_ID + "-feed", 60, shape=lambda x: isinstance(x, list))
        ck = "%s:%d" % (query.lower(), 1 if x_tok else 0)
        cached = cache.get(ck)
        if cached is not None:
            return cached, ""

        posts, errs = [], []
        bsky_url = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=%s&limit=10" % urllib.parse.quote(query, safe="")
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            fb = ex.submit(self.fetch_json, bsky_url, deadline)
            fx = None
            if x_tok:
                x_url = "https://api.x.com/2/tweets/search/recent?query=%s&max_results=8&tweet.fields=created_at,public_metrics&expansions=author_id" % urllib.parse.quote(query, safe="")
                fx = ex.submit(self.fetch_json, x_url, deadline, {"Authorization": "Bearer " + x_tok})
            try:
                bd = fb.result() or {}
                for p in (bd.get("posts") or []):
                    au = p.get("author") or {}
                    handle = au.get("handle") or "unknown"
                    name = au.get("displayName") or handle
                    rec = p.get("record") or {}
                    txt = rec.get("text") or ""
                    uri = p.get("uri") or ""
                    rkey = uri.rsplit("/", 1)[-1] if "/" in uri else ""
                    web_url = ("https://bsky.app/profile/%s/post/%s" % (handle, rkey)) if rkey else ("https://bsky.app/profile/" + handle)
                    posts.append({
                        "net": "Bluesky",
                        "author": name,
                        "handle": "@" + handle,
                        "likes": int(p.get("likeCount") or 0),
                        "reposts": int(p.get("repostCount") or 0),
                        "replies": int(p.get("replyCount") or 0),
                        "created": str(rec.get("createdAt") or "")[:16],
                        "text": txt,
                        "url": web_url,
                    })
            except Exception as e:
                errs.append("Bluesky: %s" % e)
            if fx:
                try:
                    xd = kit.redact_tree(fx.result() or {}, [x_tok])
                    users = dict((u.get("id"), u) for u in ((xd.get("includes") or {}).get("users") or []))
                    for tw in (xd.get("data") or []):
                        u = users.get(tw.get("author_id")) or {}
                        un = u.get("username") or "x_user"
                        pm = tw.get("public_metrics") or {}
                        posts.append({
                            "net": "X",
                            "author": u.get("name") or un,
                            "handle": "@" + un,
                            "likes": int(pm.get("like_count") or 0),
                            "reposts": int(pm.get("retweet_count") or 0),
                            "replies": int(pm.get("reply_count") or 0),
                            "created": str(tw.get("created_at") or "")[:16],
                            "text": tw.get("text") or "",
                            "url": "https://x.com/%s/status/%s" % (un, tw.get("id", "")),
                        })
                except Exception as e:
                    errs.append("X: %s" % e)
        posts.sort(key=lambda x: x["likes"] + x["reposts"] * 2, reverse=True)
        if posts:
            cache.put(ck, posts)
        return posts, "; ".join(errs)

    def build_rows(self, posts, has_x):
        note = "X API v2 active." if has_x else "Bluesky live (optional: set X_BEARER_TOKEN in ~/.config/social-pulse/.env to blend X posts)."
        return [
            kit.safe_row(
                "%s (%s)" % (p["author"], p["handle"]),
                "%s - %d likes - %d reposts - %s" % (p["net"], p["likes"], p["reposts"], p["created"]),
                icon="Share2",
                badge=p["net"].upper(),
                open_url=p["url"],
                copy_raw="%s %s: %s" % (p["handle"], p["url"], p["text"][:220]),
                body="%s\n\n- **Engagement:** %d likes, %d reposts, %d replies\n- **Link:** %s\n\n_%s_" % (p["text"], p["likes"], p["reposts"], p["replies"], p["url"], note),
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
            'title: "%s"' % app["title"].replace('"', '\"'),
            "icon: %s" % app["icon"],
            'description: "%s"' % app["description"].replace('"', '\"'),
            'placeholder_examples: ["rust", "local-first", "sqlite", "demo"]',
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
        x_sec = kit.get_secret(APP_ID, "X_BEARER_TOKEN")
        has_x = bool(x_sec and x_sec.value)
        if not q:
            kit.emit([kit.row("Type a topic to search social pulse", "Live Bluesky search (plus optional X_BEARER_TOKEN)", icon="Search", copy=False, body="Try `=social-pulse rust`, `=social-pulse sqlite`, or `=social-pulse demo`.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or q == "demo":
            kit.emit(self.build_rows(self.load_fixtures()["posts"], has_x))
        posts, err = self.gather_live(q)
        if not posts:
            msg = err or ('Nothing returned for "%s"' % q)
            kit.emit([kit.row("No social posts found", msg, icon="Search", copy=False, open_url="https://bsky.app/", body=msg)])
        kit.emit(self.build_rows(posts, has_x))


if __name__ == "__main__":
    kit.run_guarded(SocialPulseApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
