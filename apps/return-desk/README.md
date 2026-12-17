# Return Desk

Compare accessories issued and received when a camera kit comes back. Type `=kitback` and paste three spreadsheet columns in order (item, out, back). Tabs and vertical bars both work. The optional header is `Item|Out|Back`.

Input

```
Body | 1 | 1
Battery | 4 | 2
Cable | 1 | 2
```

Output

```
Body  /  OK
Battery  /  MISSING 2
Cable  /  EXTRA 1
```

Each line stands alone, even for identical labels. Count each accessory type from 0 to 9. Use short equipment labels of up to 48 characters starting with a letter or digit. Use plain English letters, digits, spaces, dots, underscores, plus signs, hyphens and slashes. A bad row stops the batch. The ↵ symbol separates rows in folded launcher input.

The app reads launcher input and lets you copy results. It has no network access, scripts, file access or background clipboard reads.
