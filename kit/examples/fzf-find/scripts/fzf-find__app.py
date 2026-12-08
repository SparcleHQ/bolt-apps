#!/usr/bin/env python3
"""=fzf-find <query> [in:<subdir>]: local fuzzy file search via fzf with syntax-highlighted file preview."""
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

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FILE_WORDS = tuple(_PFX + w for w in ("config.json", "fixtures.json", "bolt_app_kit.py"))
APP_ID = (_PFX[:-2] if _PFX.endswith("__") else "") or "fzf-find"
LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript", ".ts": "typescript",
    ".tsx": "tsx", ".jsx": "jsx", ".rs": "rust", ".go": "go", ".json": "json",
    ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".md": "markdown",
    ".sh": "bash", ".zsh": "bash", ".html": "html", ".css": "css",
    ".svelte": "svelte", ".sql": "sql", ".rb": "ruby", ".java": "java",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".txt": "text",
}


class FzfFindApp(object):
    def __init__(self):
        self.cfg = json.load(open(os.path.join(HERE, _PFX + "config.json"), "r", encoding="utf-8"))

    def load_fixtures(self):
        with open(os.path.join(HERE, _PFX + "fixtures.json"), "r", encoding="utf-8") as f:
            return json.load(f)

    def parse_args(self, argv):
        args = list(argv[1:])
        n = len(FILE_WORDS)
        if len(args) >= n and [os.path.basename(x) for x in args[-n:]] == list(FILE_WORDS):
            args = args[:-n]
        words = [w for w in args if w and w != "-"]
        sub = ""
        keep = []
        for w in words:
            if w.startswith("in:") and len(w) > 3:
                sub = w[3:].strip()
            else:
                keep.append(w)
        return " ".join(keep).strip(), sub

    def resolve_root(self, subdir):
        env_root = os.environ.get("BOLT_FZF_ROOT", "").strip()
        if env_root:
            base = os.path.abspath(os.path.expanduser(env_root))
        else:
            dev_dir = os.path.join(os.path.expanduser("~"), "dev")
            base = dev_dir if os.path.isdir(dev_dir) else os.path.expanduser("~")
        base_real = os.path.realpath(base)
        if not subdir:
            return base_real
        cand = os.path.realpath(os.path.join(base_real, subdir))
        if cand != base_real and not cand.startswith(base_real + os.sep):
            return base_real
        return cand if os.path.isdir(cand) else base_real

    def find_fzf(self):
        for p in ("/opt/homebrew/bin/fzf", "/usr/local/bin/fzf", "/usr/bin/fzf"):
            if os.path.isfile(p) and os.access(p, os.X_OK):
                return p
        return kit.which("fzf")

    def walk_files(self, root):
        scan = self.cfg["scan"]
        skip = set(scan["skip_dirs"])
        limit = int(scan["max_files"])
        out = []
        for cur, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in skip and not (d.startswith(".") and d != ".bolt-apps"))
            rel_dir = os.path.relpath(cur, root)
            for fn in sorted(files):
                if fn.startswith(".DS_Store"):
                    continue
                rel = fn if rel_dir == "." else os.path.join(rel_dir, fn)
                out.append(rel)
                if len(out) >= limit:
                    return out, True
        return out, False

    def rank_fzf(self, fzf_bin, query, paths):
        proc = subprocess.run([fzf_bin, "--filter", query], input="\n".join(paths), text=True, capture_output=True, timeout=6)
        if proc.returncode not in (0, 1):
            return self.rank_py(query, paths), "python fallback"
        hits = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        return hits[: self.cfg["scan"]["max_results"]], os.path.basename(fzf_bin) + " --filter"

    def rank_py(self, query, paths):
        q = query.lower().replace(" ", "")
        scored = []
        for p in paths:
            low = p.lower()
            if query.lower() in low:
                scored.append((0, len(p), p))
                continue
            pos = 0
            for ch in q:
                pos = low.find(ch, pos)
                if pos < 0:
                    break
                pos += 1
            else:
                scored.append((1, len(p), p))
        scored.sort()
        return [x[2] for x in scored[: self.cfg["scan"]["max_results"]]], "python fuzzy"

    def preview_file(self, root, rel):
        full = os.path.join(root, rel)
        base = os.path.basename(rel).lower()
        _, ext = os.path.splitext(base)
        lang = LANG_BY_EXT.get(ext, "text")
        try:
            st = os.stat(full)
            size_s = kit.fmt_bytes(st.st_size)
            mtime_s = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
        except OSError:
            return full, lang, "unknown", "unknown", "(could not stat file)"
        if any(s in base for s in self.cfg["scan"]["secret_names"]):
            return full, lang, size_s, mtime_s, "Secret-named file skipped for content preview. Use Copy to copy its path."
        try:
            with open(full, "rb") as f:
                raw = f.read(4096)
        except OSError:
            return full, lang, size_s, mtime_s, "(unreadable file)"
        if b"\x00" in raw:
            return full, lang, size_s, mtime_s, "Binary file (%s). Use Copy to copy its path." % size_s
        lines = raw.decode("utf-8", "replace").splitlines()[: self.cfg["scan"]["preview_lines"]]
        code = "\n".join(line[:140] for line in lines)
        return full, lang, size_s, mtime_s, "```%s\n%s\n```" % (lang, code)

    def row_for_match(self, rel, full, lang, size_s, mtime_s, matcher, body_md, truncated_note):
        name = os.path.basename(rel)
        parent = os.path.dirname(rel) or "."
        cap_s = " | capped at %d files" % self.cfg["scan"]["max_files"] if truncated_note else ""
        md = "%s\n\nPath: `%s`%s" % (body_md, full, cap_s)
        meta_bar = "%s | %s | %s | %s" % (lang, size_s, mtime_s, matcher)
        return kit.safe_row(
            name,
            "%s (%s)" % (parent, size_s),
            icon="FileText",
            body=md,
            badge=lang.upper()[:10],
            copy_raw=full,
            path=full,
            rel=rel,
            lang=lang,
            size=size_s,
            mtime=mtime_s,
            matcher=matcher,
            meta_bar=meta_bar,
        )

    def run_fixtures(self, query):
        fx = self.load_fixtures()
        hits = fx["files"]
        if query and query != "demo":
            q = query.lower()
            hits = [f for f in hits if q in f["rel"].lower() or q in f["snippet"].lower()]
        if not hits:
            return [kit.row("No matching local files", 'Nothing in sample index for "%s"' % query, icon="Search", copy=False,
                            path="", rel="-", lang="-", size="-", mtime="-", matcher="sample", meta_bar="No matches | sample")]
        rows = []
        for f in hits:
            full = os.path.join(fx["root"], f["rel"])
            size_s = kit.fmt_bytes(f["size_bytes"])
            md = "```%s\n%s\n```\n\nPath: `%s` (%d lines)" % (f["lang"], f["snippet"], full, f["lines"])
            rows.append(kit.safe_row(
                os.path.basename(f["rel"]),
                "%s (%s)" % (os.path.dirname(f["rel"]), size_s),
                icon="FileText",
                body=md,
                badge=f["lang"].upper()[:10],
                copy_raw=full,
                path=full,
                rel=f["rel"],
                lang=f["lang"],
                size=size_s,
                mtime=f["mtime"],
                matcher=fx["engine"],
                meta_bar="%s | %s | %s | %s" % (f["lang"], size_s, f["mtime"], fx["engine"]),
            ))
        return rows

    def run_live(self, query, subdir):
        root = self.resolve_root(subdir)
        paths, capped = self.walk_files(root)
        fzf_bin = self.find_fzf()
        if fzf_bin:
            hits, matcher = self.rank_fzf(fzf_bin, query, paths)
        else:
            hits, matcher = self.rank_py(query, paths)
        if not hits:
            return [kit.row("No matching local files", 'No path matched "%s" in %s (%d files scanned)' % (query, root, len(paths)),
                            icon="Search", copy=False, path="", rel="-", lang="-", size="-", mtime="-", matcher=matcher,
                            meta_bar="%d files scanned | %s" % (len(paths), matcher),
                            body="Root: `%s`\nScanned: %d files\nMatcher: `%s`" % (root, len(paths), matcher))]
        note = "capped" if capped else ""
        rows = []
        for rel in hits:
            full, lang, size_s, mtime_s, md = self.preview_file(root, rel)
            rows.append(self.row_for_match(rel, full, lang, size_s, mtime_s, matcher, md, note))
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
            'title: "%s"' % app["title"].replace('"', '\\"'),
            "icon: %s" % app["icon"],
            'description: "%s"' % app["description"].replace('"', '\\"'),
            'placeholder_examples: ["engine", "hero", "config.json", "README.md in:my-project", "demo"]',
            "emits: File",
            "args:",
            '  - { name: q1, from: "query.word(0)", default: "-" }',
            '  - { name: q2, from: "query.word(1)", default: "-" }',
            '  - { name: q3, from: "query.word(2)", default: "-" }',
            '  - { name: q4, from: "query.word(3)", default: "-" }',
            '  - { name: q5, from: "query.word(4)", default: "-" }',
            "bridge:",
            "  command:",
            '    macos: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} {{q3}} {{q4}} {{q5}} %s"' % (_SELF, words),
            '    linux: "python3 {{scripts_dir}}/%s {{q1}} {{q2}} {{q3}} {{q4}} {{q5}} %s"' % (_SELF, words),
            "  parse: json",
            "  timeout_seconds: 12",
            "presentation:",
            "  widget: list",
            "  title_field: title",
            "  subtitle_field: subtitle",
            "  right_widget:",
            "    kind: markdown",
            "    mode: selected_row",
            "    bind:",
            '      title: "{{row.title}}"',
            '      subtitle: "{{row.meta_bar}}"',
            '      body: "{{row.body}}"',
            "      actions: [copy]",
            "actions:",
            '  - { id: copy, kind: composer, target: row, label: Copy Path, insert: "{{row.copy_text}}" }',
        ]
        return "\n".join(lines) + "\n"

    def main(self, argv):
        if "--emit-yaml" in argv:
            sys.stdout.write(self.emit_yaml())
            return
        query, subdir = self.parse_args(argv)
        if not query:
            kit.emit([kit.row("Type a file query to fuzzy-search", "Runs local fzf across your workspace (Enter opens file, Tab reveals in Finder)",
                              icon="Search", copy=False, path="", rel="-", lang="-", size="-", mtime="-", matcher="fzf",
                              meta_bar="Local fuzzy finder | Enter Open | Tab Reveal in Finder",
                              body="Try `=fzf-find engine`, `=fzf-find README.md in:my-project`, or `=fzf-find demo`. Set `BOLT_FZF_ROOT` to override the workspace root.")])
        if os.environ.get("BOLT_APP_FIXTURE") == "1" or query == "demo":
            kit.emit(self.run_fixtures(query))
        kit.emit(self.run_live(query, subdir))


if __name__ == "__main__":
    kit.run_guarded(FzfFindApp().main, sys.argv, debug=bool(os.environ.get("BOLT_APP_DEBUG")))
