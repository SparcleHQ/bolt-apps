# Cue Sheet

Subtitle editors can review bilingual SRT in a spreadsheet and restore the original cue numbers, timing and line breaks without retyping them.

1. Paste a short SRT excerpt after `=cuesheet`. Copy the result into a blank sheet as tab-separated text.
2. Edit only the text after each ✎. Keep ↳ continuation rows in order.
3. Copy all three columns including the header into `=cueback`. Inspect any ⚠ rows against the source before saving.

Input

```srt
007
00:00:01,250 --> 00:00:03,800
Last ferry.
末班渡輪。
```

Sheet

```tsv
Cue	Timing	Caption
#007	00:00:01,250 --> 00:00:03,800	✎ Last ferry.
↳		✎ 末班渡輪。
```

Use numbered SRT with comma milliseconds and blank lines between cues. Keep one text line per cell. Write literal percent, quote, tab and return arrow as `%25`, `%22`, `%09` and `%21B5` when editing a cell. Output uses LF and omits the byte order mark. Check timings separately. Missing rows and reordered lines cannot be detected.

**Launcher paste.** Both commands accept LF, CRLF and a single line with `↵` in place of each line break. For instance, `007↵00:00:01,250 --> 00:00:03,800↵Last ferry.↵末班渡輪。` gives the sheet above. Two consecutive markers separate cues. Keep real tabs between sheet columns. Spaces cannot reconstruct a missing tab.

When the input has real line breaks, a literal `↵` in the text survives the round trip. If the launcher flattens the original SRT, literal arrows become indistinguishable from breaks. Use a paste that preserves actual newlines for those subtitles.

Both commands read launcher input and can copy output. They never open files or contact a server.
