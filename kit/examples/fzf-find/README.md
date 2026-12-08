# FZF File Finder

Fuzzy-finds local workspace files using `fzf --filter` (falling back to pure-Python subsequence matching when `fzf` is not installed) and renders file metadata beside a syntax-highlighted code preview. Runs completely locally with no network calls.

**Target folder:** defaults to your `dev` workspace folder under `$HOME` (or `BOLT_FZF_ROOT` when set, otherwise `$HOME`). Append `in:<subfolder>` to narrow the walk inside that root. Press `Enter` on a result to open the file, `Tab` for Open / Reveal in Finder / Copy path, or `Copy Path` in the preview footer.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/fzf-find --personal
./bolt-apps check kit/examples/fzf-find
./bolt-apps pack kit/examples/fzf-find --personal --version 1.2.0 --out ../fzf-find-1.2.0.boltpack
./bolt-apps verify ../fzf-find-1.2.0.boltpack
```

## Notes
- Secret-named files (`.env`, `.pem`, `.key`, `id_rsa`) never have their contents read into previews; only their metadata and path are shown.
- Rebuild the manifest after editing `config.json` or `app.py`: `python3 scripts/fzf-find__app.py --emit-yaml > utilities/fzf-find.yaml` (from inside the app folder).
