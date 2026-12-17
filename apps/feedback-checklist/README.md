# Client feedback checklist

Turn client revisions copied from an email or chat into a fresh Markdown checklist for a GitHub issue or project document. Designed for web developers and designers who receive a mix of bulleted and numbered feedback.

1. Open the Boltex launcher and type `=feedback-checklist`.
2. Paste one comment per line.
3. Copy the resulting checklist into your work tracker.

The app restores line breaks from Boltex launcher paste, then trims indentation and trailing spaces, ignores blank lines, removes common bullet/number markers, and keeps the first occurrence of exact duplicate feedback. Previously checked items become unchecked in the new list. Identical wording is deduplicated after removing markers; slightly different notes remain separate. Paste the feedback only, not its heading or signature; long comments should occupy one line.

Input:
```text
• Fix navigation at 375px
2. Increase heading contrast
- Fix navigation at 375px
* Add the event date
```

Output:
```text
- [ ] Fix navigation at 375px
- [ ] Increase heading contrast
- [ ] Add the event date
```

**Permissions:** Reads what you paste into the launcher; the output can be copied to the clipboard. No network, filesystem, external scripts, or AI inference at runtime.

**Development disclosure:** AI assisted with drafting and testing. No private client data is included in the examples.
