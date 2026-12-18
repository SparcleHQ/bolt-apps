# Handover dates

Paste dispatch or project notes after `=dates` to see only the lines where swapping day and month changes the date. This saves checking each line by hand.

Input

```text
Unload 03/04/2027
Ship 17/04/2027
مراجعة ٠٥/٠٦/٢٠٢٧
Send 2027-03-04
```

Output

```text
Unload 03/04/2027
مراجعة 05/06/2027
```

Use `=dateask` followed by a task reference to request a year-month-day date in English and Arabic.

The filter covers zero-padded slash dates with years 1900 through 2099. Both leading numbers must be 01 through 12 and different. It converts Arabic-Indic digits throughout each returned line and removes repeated lines. A matching identifier can also appear. An empty result only means no matching pattern was found.

The app reads launcher input and can copy output to the clipboard. It runs locally without files or network access.
