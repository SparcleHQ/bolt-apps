# Patchlist

When a review changes hands, a rename needs one check covering both paths. A deletion needs a search for old references. Patchlist writes those prompts for you.

Paste tab-separated output from `git diff --name-status -M` after `=patchlist`. For staged files, add `--cached` to the Git command.

```text
R100	old guide.md	guide.md
D	shop/v1.txt
```

```markdown
- [ ] `R100` Check links from `old guide.md` to `guide.md`
- [ ] `D` Find stale references to `shop/v1.txt`
```

Mark the rename `[x]` in your editor. Paste both tasks back into `=patchlist`, optionally followed by new Git rows. Only the deletion remains. An exact completed task drops out. Add a note after its closing backtick to keep it. If all tasks are complete the result is empty.

Use ordinary text output with tabs. Add, modify, delete, rename, copy, type change and unmerged rows get prompts. Other rows, including paths with backticks, stay visible for manual review. Git quoting stays intact. Check file names before sharing.

Patchlist reads launcher input and can copy the result. It never runs Git, opens files or connects to a service.
