# Shipcheck

Release leads and QA can turn build notes into a Jira search for tickets outside Done. Skip collecting keys, removing repeats and typing a filter by hand.

Type `=shipcheck ` in the launcher and paste this sample.

```text
[PAY-42] Retry declined cards
feature/WEB-7-cart
https://example.com/browse/QA-18
Retest PAY-42,WEB-7 · UTF-8 export
```

```jql
key in (PAY-42, WEB-7, QA-18) AND statusCategory != Done
```

Check the keys, press Enter to copy, then run the query in Jira. Start with `=shipcheck +all ` to include Done tickets.

Use uppercase project codes of 2 to 10 letters or digits, starting with a letter, then a hyphen and 1 to 9 digits without leading zeros. Use a `/browse/` link for mixed case or ambiguous codes such as UTF-8. Separate links with spaces. Some labels resemble tickets. A match never proves a ticket exists or a release is ready.

The app reads launcher input and copies the result to the clipboard. It runs locally without network access.
