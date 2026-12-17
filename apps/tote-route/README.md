# Tote Route

Small shops can skip sorting twice. Paste the original cells into `=pickrun` to walk by bin and `=packrun` to check by tote. Both keep repeats and omit columns after Qty.

## Example

Include the header and tabs. Reserve ↵ for row breaks.

```text
Tote	Bin	SKU	Qty	Note
T-01	B-04	INK-2	1	Gift
T-02	A-03	PEN-7	3	Rush
T-01	A-03	PEN-7	2	Gift
```

Picking list

```text
A-03 | T-01 | PEN-7 x 2
A-03 | T-02 | PEN-7 x 3
B-04 | T-01 | INK-2 x 1
```

Packing list

```text
T-01 | A-03 | PEN-7 x 2
T-01 | B-04 | INK-2 x 1
T-02 | A-03 | PEN-7 x 3
```

Use T-00 and A-00 to Z-99 formats. SKUs allow 1 to 24 uppercase letters, digits, dashes and underscores, starting with a letter or digit. Use quantities 1 to 9999 without leading zeros. Avoid quotes and multiline cells. Empty lines are ignored. A malformed row stops the batch.

The app reads launcher input and copies results locally. Use nonpersonal codes.
