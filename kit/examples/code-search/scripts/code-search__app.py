#!/usr/bin/env python3
"""=code-search <pattern | demo>: live public OSS code search (grep.app + optional GITHUB_TOKEN)."""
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
import html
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
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "code-search"
EXT_LANG = {".py": "python", ".ts": "typescript", ".tsx": "tsx", ".js": "javascript", ".jsx": "jsx", ".rs": "rust", ".go": "go", ".java": "java", ".rb": "ruby", ".svelte": "svelte", ".sql": "sql", ".sh": "bash"}


class CodeSearchApp(object):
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

    def strip_snippet(self, snippet_html):
        # Extract line numbers + plain lines from grep.app highlighted HTML table
        lines = []
        for m in re.finditer(r"<pre[^>]*>(.*?)</pre>", snippet_html or "", re.S):
            txt = re.sub(r"<[^>]+>", "", m.group(1))
            txt = html.unescape(txt).rstrip()
            lines.append(txt[:140])
        if not lines:
            plain = html.unescape(re.sub(r"<[^>]+>", "", snippet_html or ""))
            lines = [ln[:140] for ln in plain.splitlines() if ln.strip()]
        return "\n".join(lines[:24])

    def build_row(self, repo, fpath, branch, line_no, source_tag, snippet, url):
        _, ext = os.path.splitext(fpath.lower())
        lang = EXT_LANG.get(ext, "text")
        ln = str(line_no or 1)
        br = branch or "main"
        link_md = ("Open in repo: [`%s` · `%s:%s`](%s)" % (repo, fpath, ln, url)) if url else ("Repo: `%s` (`%s`)" % (repo, br))
        md = "```%s\n%s\n```\n\n%s" % (lang, snippet or "(empty snippet)", link_md)
        meta_bar = "%s:%s | %s | %s (%s)" % (fpath, ln, lang, source_tag, br)
        return kit.safe_row(
            "%s - %s:%s" % (repo, fpath, ln),
            "%s - %s - %s" % (lang, source_tag, br),
            icon="Code2",
            badge=lang.upper()[:10],
            open_url=url,
            copy_raw=snippet or fpath,
            body=md,
            repo=repo,
            file=fpath,
            line=ln,
            lang=lang,
            provider=source_tag,
            branch=br,
            meta_bar=meta_bar,
        )

    def gather_live(self, query):
        deadline = time.time() + float(self.cfg["api"]["total_budget_s"])
        cache = kit.Cache(APP_ID + "-grep", 90, shape=lambda x: isinstance(x, list))
        gh_sec = kit.get_secret(APP_ID, "GITHUB_TOKEN")
        gh_tok = (gh_sec.value or "") if gh_sec else ""
        ck = "%s:%d" % (query.lower(), 1 if gh_tok else 0)
        cached = cache.get(ck)
        if cached is not None:
            return cached, ""

        results, errs = [], []
        g_url = "https://grep.app/api/search?q=%s" % urllib.parse.quote(query, safe="")
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            fg = ex.submit(self.fetch_json, g_url, deadline)
            fgh = None
            if gh_tok:
                gh_url = "https://api.github.com/search/code?q=%s&per_page=5" % urllib.parse.quote(query, safe="")
                fgh = ex.submit(self.fetch_json, gh_url, deadline, {"Authorization": "Bearer " + gh_tok, "Accept": "application/vnd.github.text-match+json"})
            try:
                gdata = fg.result()
                for h in ((gdata.get("hits") or {}).get("hits") or [])[:8]:
                    r_v, p_v, b_v = h.get("repo"), h.get("path"), h.get("branch")
                    repo = (r_v if isinstance(r_v, str) else (r_v or {}).get("raw")) or "unknown/repo"
                    fpath = (p_v if isinstance(p_v, str) else (p_v or {}).get("raw")) or "file"
                    branch = (b_v if isinstance(b_v, str) else (b_v or {}).get("raw")) or "HEAD"
                    c_v = h.get("content")
                    snip_html = (c_v.get("snippet") if isinstance(c_v, dict) else str(c_v or "")) or ""
                    m_ln = re.search(r'data-line="(\d+)"', snip_html)
                    line_no = m_ln.group(1) if m_ln else "1"
                    code = self.strip_snippet(snip_html)
                    url = "https://github.com/%s/blob/%s/%s#L%s" % (repo, urllib.parse.quote(branch, safe=""), urllib.parse.quote(fpath.lstrip("/"), safe="/"), line_no)
                    results.append({"repo": repo, "file": fpath, "branch": branch, "line": line_no, "source": "grep.app", "snippet": code, "url": url})
            except Exception as e:
                errs.append("grep.app: %s" % e)
            if fgh:
                try:
                    ghd = kit.redact_tree(fgh.result(), [gh_tok])
                    for it in (ghd.get("items") or [])[:5]:
                        repo = (it.get("repository") or {}).get("full_name") or "unknown/repo"
                        fpath = it.get("path") or "file"
                        tms = it.get("text_matches") or []
                        frag = tms[0].get("fragment", "") if tms else ""
                        results.append({"repo": repo, "file": fpath, "branch": "default", "line": "1", "source": "github-code", "snippet": frag[:1600], "url": it.get("html_url") or ""})
                except Exception as e:
                    errs.append("github: %s" % e)
        if results:
            cache.put(ck, results)
        return results, "; ".join(errs)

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
            'placeholder_examples: ["AbortController", "useEffect", "tokio::spawn", "demo"]',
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
            '      title: "{{row.repo}}"',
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
            kit.emit([kit.row("Type a code pattern or symbol", "Try =code-search AbortController, useEffect, tokio::spawn, or demo", icon="Search", copy=False, open_url="https://grep.app/", repo="OSS Code Search", file="-", line="-", lang="-", provider="grep.app", branch="-", meta_bar="Live grep.app + optional GITHUB_TOKEN", body="Search open-source repositories live via `grep.app`.\n\n- Examples: `AbortController`, `useEffect`, `tokio::spawn`, `demo`\n- Optional BYO key: `GITHUB_TOKEN` in `~/.config/code-search/.env` adds GitHub Code Search matches.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or query == "demo":
            fx = self.load_fixtures()
            hits = [h for h in fx["hits"] if query == "demo" or query.lower() in (h["repo"] + " " + h["file"] + " " + h["snippet"]).lower()] or fx["hits"]
            kit.emit([self.build_row(h["repo"], h["file"], h["branch"], h["line"], h["source"], h["snippet"], h["url"]) for h in hits])
        hits, err = self.gather_live(query)
        if not hits:
            msg = err or ('Nothing returned from grep.app for "%s"' % query)
            kit.emit([kit.row("No matching OSS snippets", msg, icon="Search", copy=False, open_url="https://grep.app/", repo="grep.app", file="-", line="-", lang="-", provider="live", branch="-", meta_bar="No matches", body=msg)])
        kit.emit([self.build_row(h["repo"], h["file"], h["branch"], h["line"], h["source"], h["snippet"], h["url"]) for h in hits])


if __name__ == "__main__":
    kit.run_guarded(CodeSearchApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
