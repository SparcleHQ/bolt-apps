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

Use numbered SRT with comma milliseconds and blank lines between cues. Keep one text line per cell. Write literal percent, quote and tab as `%25`, `%22` and `%09`. Output uses LF and omits the byte order mark. Check timings separately. Missing rows and reordered lines cannot be detected.

Both commands read launcher input and can copy output. They never open files or contact a server.
