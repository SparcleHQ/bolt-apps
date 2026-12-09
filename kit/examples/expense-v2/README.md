# Expense Tracker v2

Reference Bolt Apps v2 app showing:

- Persistent SQLite storage (`storage.mode: sqlite`, `BOLT_APP_DATA_DIR`)
- Non-secret app settings (`settings:`: currency, monthly budget, default category)
- Scoped drop/paste intake (`accepts.files` + `accepts.paste`)
- Local capabilities (`capabilities: [ocr, extract_text, local_ai]`)
- Declarative two-stage flow (`ingest` -> `review` form or editable table -> `commit` -> dashboard views)

Check and run unit tests from the repository root:

```bash
./bolt-apps lint kit/examples/expense-v2 --personal
python3 -m unittest kit/python/tests/test_expense_v2.py
```
