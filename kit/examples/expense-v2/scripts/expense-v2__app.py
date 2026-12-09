#!/usr/bin/env python3
"""Expense Tracker v2 - Bolt Apps v2 reference implementation.

Demonstrates:
- Per-app persistent SQLite storage in BOLT_APP_DATA_DIR
- App settings via BOLT_SETTING_* (currency, monthly_budget, default_category)
- Two-stage accepts flow:
    1) BOLT_ACCEPT_STAGE=ingest -> reads BOLT_ACCEPT_FILES_JSON (with pre-populated
       extracted_text from Bolt's OCR / extract_text engine + optional local AI refinement),
       emits {"review": {"kind": "form" | "table", ...}}
    2) BOLT_ACCEPT_STAGE=commit -> reads BOLT_ACCEPT_COMMIT_JSON, persists rows in
       SQLite, and returns refreshed dashboard rows for standard Left List + Right Dashboard.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

CATEGORIES = ["Meals", "Travel", "Groceries", "Software", "Utilities", "Shopping", "Other"]

CATEGORY_KEYWORDS = {
    "Meals": ["coffee", "cafe", "restaurant", "lunch", "dinner", "burger", "pizza", "Starbucks", "Blue Bottle", "doordash", "ubereats"],
    "Travel": ["uber", "lyft", "airline", "flight", "hotel", "delta", "united", "parking", "transit", "train", "taxi", "gas"],
    "Groceries": ["trader joe", "whole foods", "grocery", "market", "safeway", "costco", "kroger"],
    "Software": ["github", "openai", "aws", "cloudflare", "figma", "notion", "vercel", "adobe", "apple.com/bill"],
    "Utilities": ["electric", "water", "internet", "comcast", "verizon", "at&t", "utility", "pg&e"],
    "Shopping": ["amazon", "target", "walmart", "ikea", "apple store"],
}


def app_data_dir() -> Path:
    raw = os.environ.get("BOLT_APP_DATA_DIR") or os.path.join(os.path.expanduser("~"), ".bolt-expense-v2")
    p = Path(raw)
    p.mkdir(parents=True, exist_ok=True)
    return p


def connect_db() -> sqlite3.Connection:
    db_path = app_data_dir() / "expenses.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            spent_on TEXT NOT NULL,
            merchant TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT 'manual',
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS expense_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_id INTEGER NOT NULL,
            description TEXT NOT NULL,
            qty REAL NOT NULL DEFAULT 1,
            unit_price REAL NOT NULL DEFAULT 0,
            amount REAL NOT NULL DEFAULT 0,
            FOREIGN KEY(expense_id) REFERENCES expenses(id) ON DELETE CASCADE
        )
        """
    )
    conn.commit()
    return conn


def get_settings() -> dict[str, Any]:
    currency = os.environ.get("BOLT_SETTING_CURRENCY", "USD").strip() or "USD"
    default_cat = os.environ.get("BOLT_SETTING_DEFAULT_CATEGORY", "Other").strip() or "Other"
    if default_cat not in CATEGORIES:
        default_cat = "Other"
    try:
        budget = float(os.environ.get("BOLT_SETTING_MONTHLY_BUDGET", "2000") or "2000")
    except ValueError:
        budget = 2000.0
    return {
        "currency": currency,
        "monthly_budget": max(0.0, budget),
        "default_category": default_cat,
    }


def guess_category(text: str, default_cat: str) -> str:
    low = text.lower()
    for cat, kws in CATEGORY_KEYWORDS.items():
        if any(kw.lower() in low for kw in kws):
            return cat
    return default_cat


def normalize_date(raw: str) -> str:
    s = raw.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%d/%m/%Y", "%m/%d/%y"):
        try:
            return dt.datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return dt.date.today().strftime("%Y-%m-%d")


def parse_amount(raw: Any) -> float | None:
    if isinstance(raw, (int, float)):
        return round(float(raw), 2)
    if not isinstance(raw, str):
        return None
    cleaned = re.sub(r"[^0-9.\-]", "", raw.strip())
    if not cleaned:
        return None
    try:
        val = float(cleaned)
        return round(abs(val), 2)
    except ValueError:
        return None


def try_local_ai_extract(text: str) -> dict[str, Any] | None:
    url = os.environ.get("BOLT_CAPABILITY_URL", "").strip()
    token = os.environ.get("BOLT_CAPABILITY_TOKEN", "").strip()
    if not url or not token or not text.strip():
        return None
    prompt = (
        "Extract receipt fields as JSON with keys merchant, date (YYYY-MM-DD), "
        "amount (grand total decimal string), category (one of Meals, Travel, Groceries, Software, Utilities, Shopping, Other), "
        "notes (receipt #, tax, payment terms, or memo), and line_items (list of objects with keys description, qty, unit_price, amount):\n\n"
        + text[:6000]
    )
    body = json.dumps({"task": "extract_json", "prompt": prompt, "text": text[:6000]}).encode("utf-8")
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/local_ai",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok") or not data.get("output"):
            return None
        parsed = json.loads(data["output"])
        if not isinstance(parsed, dict):
            return None
        return parsed
    except (OSError, urllib.error.URLError, ValueError, json.JSONDecodeError):
        return None


_MERCHANT_SKIP_RE = re.compile(
    r"^(?:sales\s+receipt|receipt|invoice|tax\s+invoice|sold\s+to|ship\s+to|bill\s+to|"
    r"receipt\s*#|receipt\s+date|p\.?\s*o\.?\s*#|due\s+date|date|description|unit\s+price|"
    r"qty|quantity|amount|subtotal|sales\s+tax|tax|total|terms\s*&?\s*conditions)\b",
    re.IGNORECASE,
)
_ADDRESS_NOISE_RE = re.compile(
    r"(?:^\d+\s+[A-Za-z]|,\s*[A-Z]{2}\s+\d{5}\b|^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$|"
    r"^\d{4}-\d{2}-\d{2}$|^[$\u20ac\u00a3]?\s*[0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?$)",
    re.IGNORECASE,
)
_BUSINESS_HINT_RE = re.compile(
    r"\b(?:inc\.?|llc|corp\.?|ltd\.?|co\.?|repair|coffee|cafe|market|store|shop|"
    r"restaurant|bakery|grocer|pharmacy|hotel|airlines?|services?)\b",
    re.IGNORECASE,
)
_SUMMARY_OR_HEADER_RE = re.compile(
    r"^(?:subtotal|sub\s+total|sales\s+tax|tax\b|total\b|grand\s+total|receipt\s+total|"
    r"sales\s+receipt|amount\s+due|balance\s+due|description\b|unit\s+price\b|qty\b|"
    r"amount\b|sold\s+to\b|ship\s+to\b|bill\s+to\b|receipt\s*#|p\.?\s*o\.?\s*#|"
    r"due\s+date|receipt\s+date|terms\b|payment\b|please\s+make\s+checks)",
    re.IGNORECASE,
)


def _pick_merchant(lines: list[str], ai_merchant: str) -> str:
    if ai_merchant and not _MERCHANT_SKIP_RE.match(ai_merchant):
        return ai_merchant[:80]

    candidates: list[str] = []
    skip_party_block = 0
    for ln in lines[:25]:
        low = ln.lower()
        if re.match(r"^(?:sold|ship|bill)\s+to\b", low):
            skip_party_block = 3
            continue
        if _MERCHANT_SKIP_RE.match(ln) or _ADDRESS_NOISE_RE.match(ln):
            continue
        if not any(c.isalpha() for c in ln):
            continue
        if skip_party_block > 0:
            skip_party_block -= 1
            if not _BUSINESS_HINT_RE.search(ln):
                continue
        candidates.append(ln[:80])

    for cand in candidates:
        if _BUSINESS_HINT_RE.search(cand):
            return cand
    if candidates:
        return candidates[0]
    return ai_merchant[:80] if ai_merchant else (lines[0][:80] if lines else "Receipt")


def _extract_receipt_notes(text: str, ai_notes: str) -> str:
    notes_parts: list[str] = []
    if ai_notes.strip():
        notes_parts.append(ai_notes.strip())

    patterns = [
        (r"(?:receipt\s*#|invoice\s*#)\s*[:\-]?\s*([A-Za-z0-9\-/]+)", "Receipt #"),
        (r"(?:p\.?\s*o\.?\s*#)\s*[:\-]?\s*([A-Za-z0-9\-/]+)", "P.O.# "),
        (r"(sales\s+tax[^\n]{0,30}[0-9]+(?:\.[0-9]{2})?)", ""),
        (r"(payment\s+is\s+due[^\n]{0,60})", ""),
    ]
    for pat, prefix in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if not m:
            continue
        val = re.sub(r"\s+", " ", m.group(1)).strip()
        line = f"{prefix}{val}".strip()
        if line and line.lower() not in "\n".join(notes_parts).lower():
            notes_parts.append(line)

    return "\n".join(notes_parts)[:2000]


def _fmt_num(val: float | None) -> str:
    if val is None:
        return ""
    if val.is_integer():
        return str(int(val))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def parse_receipt_line_items(
    text: str, ai_items: Any = None
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    if isinstance(ai_items, list) and ai_items:
        for idx, item in enumerate(ai_items):
            if not isinstance(item, dict):
                continue
            desc = str(item.get("description") or item.get("name") or "").strip()
            amt = parse_amount(item.get("amount"))
            unit_p = parse_amount(item.get("unit_price"))
            qty_raw = item.get("qty", 1)
            qty_val = parse_amount(qty_raw)
            if not desc and amt is None:
                continue
            rows.append(
                {
                    "id": f"item-{idx + 1}",
                    "cells": {
                        "description": desc[:120],
                        "qty": _fmt_num(qty_val if qty_val is not None else 1.0),
                        "unit_price": f"{unit_p:.2f}" if unit_p is not None else "",
                        "amount": f"{amt:.2f}" if amt is not None else "",
                    },
                    "selected": True,
                }
            )
        if rows:
            return rows[:50]

    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]

    # Strategy A: row-by-row items, either 4-col (`desc unit_price qty amount`) or `desc amount`.
    for ln in lines:
        if _SUMMARY_OR_HEADER_RE.match(ln):
            continue
        if _ADDRESS_NOISE_RE.match(ln):
            continue
        m3 = re.match(
            r"^(.+?)\s+[$\u20ac\u00a3]?\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})\s+([0-9]+(?:\.[0-9]+)?)\s+[$\u20ac\u00a3]?\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})$",
            ln,
        )
        if m3:
            desc, u_raw, q_raw, a_raw = m3.group(1).strip(), m3.group(2), m3.group(3), m3.group(4)
            unit_p = parse_amount(u_raw)
            qty_val = parse_amount(q_raw)
            amt = parse_amount(a_raw)
            if desc and not _SUMMARY_OR_HEADER_RE.match(desc) and amt is not None:
                rows.append(
                    {
                        "id": f"item-{len(rows) + 1}",
                        "cells": {
                            "description": desc[:120],
                            "qty": _fmt_num(qty_val if qty_val is not None else 1.0),
                            "unit_price": f"{unit_p:.2f}" if unit_p is not None else "",
                            "amount": f"{amt:.2f}",
                        },
                        "selected": True,
                    }
                )
                continue

        m1 = re.match(
            r"^(.+?)\s+[$\u20ac\u00a3]?\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})$",
            ln,
        )
        if m1:
            desc, a_raw = m1.group(1).strip(), m1.group(2)
            amt = parse_amount(a_raw)
            if (
                desc
                and any(c.isalpha() for c in desc)
                and not _SUMMARY_OR_HEADER_RE.match(desc)
                and not re.match(r"^(?:subtotal|sub\s+total|tax|sales\s+tax|total)\b", desc, re.IGNORECASE)
                and amt is not None
            ):
                rows.append(
                    {
                        "id": f"item-{len(rows) + 1}",
                        "cells": {
                            "description": desc[:120],
                            "qty": "1",
                            "unit_price": f"{amt:.2f}",
                            "amount": f"{amt:.2f}",
                        },
                        "selected": True,
                    }
                )

    if rows:
        return rows[:50]

    # Strategy B: Vision OCR columnar blocks (e.g. DESCRIPTION ... UNIT PRICE ... QTY ... AMOUNT).
    col_markers = {"description": -1, "unit_price": -1, "qty": -1, "amount": -1}
    for i, ln in enumerate(lines):
        low = ln.lower()
        if low == "description" and col_markers["description"] == -1:
            col_markers["description"] = i
        elif low in ("unit price", "price") and col_markers["unit_price"] == -1:
            col_markers["unit_price"] = i
        elif low in ("qty", "quantity") and col_markers["qty"] == -1:
            col_markers["qty"] = i
        elif low == "amount" and col_markers["amount"] == -1:
            col_markers["amount"] = i

    if col_markers["description"] >= 0 and col_markers["amount"] >= 0:
        header_positions = sorted((pos, name) for name, pos in col_markers.items() if pos >= 0)

        def block_lines(col_name: str) -> list[str]:
            idx_pos = next((j for j, (_, nm) in enumerate(header_positions) if nm == col_name), -1)
            if idx_pos < 0:
                return []
            start = header_positions[idx_pos][0] + 1
            end = header_positions[idx_pos + 1][0] if idx_pos + 1 < len(header_positions) else len(lines)
            out_lines: list[str] = []
            for raw_ln in lines[start:end]:
                if _SUMMARY_OR_HEADER_RE.match(raw_ln):
                    break
                out_lines.append(raw_ln)
            return out_lines

        descs = [d for d in block_lines("description") if any(c.isalpha() for c in d)]
        unit_prices = [parse_amount(x) for x in block_lines("unit_price")]
        unit_prices = [x for x in unit_prices if x is not None]
        qtys = [parse_amount(x) for x in block_lines("qty")]
        qtys = [x for x in qtys if x is not None]
        amts = [parse_amount(x) for x in block_lines("amount")]
        amts = [x for x in amts if x is not None]

        count = min(len(descs), len(amts)) if amts else len(descs)
        for i in range(count):
            unit_p = unit_prices[i] if i < len(unit_prices) else (amts[i] if i < len(amts) else None)
            qty_val = qtys[i] if i < len(qtys) else 1.0
            amt_val = amts[i] if i < len(amts) else (round(unit_p * qty_val, 2) if unit_p is not None else None)
            rows.append(
                {
                    "id": f"item-{i + 1}",
                    "cells": {
                        "description": descs[i][:120],
                        "qty": _fmt_num(qty_val),
                        "unit_price": f"{unit_p:.2f}" if unit_p is not None else "",
                        "amount": f"{amt_val:.2f}" if amt_val is not None else "",
                    },
                    "selected": True,
                }
            )
        if rows:
            return rows[:50]

    return rows


def parse_single_receipt(text: str, default_cat: str) -> tuple[dict[str, str], list[dict[str, Any]]]:
    if not text.strip():
        return (
            {
                "merchant": "",
                "amount": "",
                "date": dt.date.today().strftime("%Y-%m-%d"),
                "category": default_cat,
                "notes": "",
            },
            [
                {
                    "id": "item-1",
                    "cells": {"description": "", "qty": "1", "unit_price": "", "amount": ""},
                    "selected": True,
                }
            ],
        )

    ai = try_local_ai_extract(text) or {}
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    merchant = _pick_merchant(lines, str(ai.get("merchant") or ""))

    # Find grand total first (supporting multi-word labels & Vision newlines),
    # then non-subtotal total, then largest currency amount.
    amount_val: float | None = parse_amount(ai.get("amount"))
    if amount_val is None:
        grand_match = re.findall(
            r"(?:sales\s+receipt\s+total|receipt\s+total|grand\s+total|invoice\s+total|"
            r"order\s+total|total\s+due|amount\s+due|balance\s+due)"
            r"[^0-9]{0,40}[$\u20ac\u00a3]?\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})",
            text,
            flags=re.IGNORECASE,
        )
        if grand_match:
            amount_val = parse_amount(grand_match[-1])
    if amount_val is None:
        total_match = re.findall(
            r"(?<!sub)\btotal\b[^0-9]{0,40}[$\u20ac\u00a3]?\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})",
            text,
            flags=re.IGNORECASE,
        )
        if total_match:
            amount_val = parse_amount(total_match[-1])
    if amount_val is None:
        any_money = re.findall(r"[$\u20ac\u00a3]\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})", text)
        nums = [parse_amount(x) for x in any_money]
        valid_nums = [n for n in nums if n is not None]
        if valid_nums:
            amount_val = max(valid_nums)

    date_str = str(ai.get("date") or "")
    if not date_str:
        labeled_date = re.search(
            r"(?:receipt\s+date|invoice\s+date|date)\D{0,20}(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
            text,
            flags=re.IGNORECASE,
        )
        m = labeled_date or re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", text)
        date_str = normalize_date(m.group(1)) if m else dt.date.today().strftime("%Y-%m-%d")
    else:
        date_str = normalize_date(date_str)

    ai_cat = str(ai.get("category") or "")
    cat = ai_cat if ai_cat in CATEGORIES else guess_category(text, default_cat)
    notes = _extract_receipt_notes(text, str(ai.get("notes") or ""))
    line_items = parse_receipt_line_items(text, ai.get("line_items"))

    return (
        {
            "merchant": merchant,
            "amount": f"{amount_val:.2f}" if amount_val is not None else "",
            "date": date_str,
            "category": cat,
            "notes": notes,
        },
        line_items,
    )


def try_parse_csv_rows(raw_text: str, default_cat: str) -> list[dict[str, Any]] | None:
    lines = [ln for ln in raw_text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    sample = "\n".join(lines[:5])
    delimiter = "\t" if sample.count("\t") >= sample.count(",") else ","
    if delimiter not in sample:
        return None

    reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    if not reader.fieldnames:
        return None
    headers = {h.strip().lower(): h for h in reader.fieldnames if h}

    def pick(row: dict[str, Any], candidates: tuple[str, ...]) -> str:
        for c in candidates:
            for hk, orig in headers.items():
                if c in hk and row.get(orig):
                    return str(row[orig]).strip()
        return ""

    out: list[dict[str, Any]] = []
    for idx, row in enumerate(reader):
        amt = parse_amount(pick(row, ("amount", "debit", "total", "price", "cost")))
        desc = pick(row, ("description", "merchant", "payee", "name", "memo", "title"))
        raw_date = pick(row, ("date", "posted", "time"))
        cat_raw = pick(row, ("category", "type"))
        if not desc and amt is None:
            continue
        cat = next((c for c in CATEGORIES if c.lower() == cat_raw.lower()), None)
        if cat is None:
            cat = guess_category(desc, default_cat)
        out.append(
            {
                "id": f"row-{idx + 1}",
                "cells": {
                    "date": normalize_date(raw_date) if raw_date else dt.date.today().strftime("%Y-%m-%d"),
                    "merchant": desc[:80] or f"Transaction {idx + 1}",
                    "category": cat,
                    "amount": f"{amt:.2f}" if amt is not None else "0.00",
                    "notes": pick(row, ("note", "memo", "account")),
                },
                "selected": amt is not None and amt > 0,
                **({"warning": "Missing or zero amount"} if not amt else {}),
            }
        )
    return out if len(out) >= 2 else None


def load_ingest_text(intake: dict[str, Any]) -> tuple[str, str]:
    parts: list[str] = []
    source_name = "paste"
    if intake.get("text"):
        parts.append(str(intake["text"]))
    files = intake.get("files") or []
    for f in files:
        source_name = str(f.get("name") or source_name)
        if f.get("extracted_text"):
            parts.append(str(f["extracted_text"]))
            continue
        p = f.get("path")
        name_low = source_name.lower()
        mime_low = str(f.get("mime") or "").lower()
        if p and (
            name_low.endswith((".csv", ".tsv", ".txt"))
            or mime_low.startswith("text/")
        ):
            try:
                parts.append(Path(p).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
    return "\n\n".join(x for x in parts if x.strip()), source_name


def handle_ingest() -> dict[str, Any]:
    intake_path = os.environ.get("BOLT_ACCEPT_FILES_JSON", "")
    if not intake_path or not os.path.exists(intake_path):
        raise SystemExit("BOLT_ACCEPT_FILES_JSON missing")
    intake = json.loads(Path(intake_path).read_text(encoding="utf-8"))
    settings = get_settings()
    raw_text, source_name = load_ingest_text(intake)

    csv_rows = try_parse_csv_rows(raw_text, settings["default_category"]) if raw_text else None
    if csv_rows:
        return {
            "review": {
                "kind": "table",
                "title": f"Import {len(csv_rows)} Expenses",
                "subtitle": f"From {source_name}",
                "submit_label": "Import selected",
                "columns": [
                    {"key": "date", "label": "Date", "type": "date"},
                    {"key": "merchant", "label": "Merchant", "type": "text"},
                    {"key": "category", "label": "Category", "type": "select", "options": CATEGORIES},
                    {"key": "amount", "label": f"Amount ({settings['currency']})", "type": "number"},
                    {"key": "notes", "label": "Notes", "type": "text"},
                ],
                "rows": csv_rows[:200],
                "meta": {"source": source_name},
            }
        }

    vals, line_items = parse_single_receipt(raw_text, settings["default_category"])
    return {
        "review": {
            "kind": "form",
            "title": "New Expense" if not raw_text.strip() else "Confirm Expense",
            "submit_label": "Save expense",
            "fields": [
                {"name": "merchant", "type": "text", "label": "Merchant", "required": True},
                {"name": "amount", "type": "number", "label": f"Amount ({settings['currency']})", "required": True, "min": 0},
                {"name": "date", "type": "date", "label": "Date", "required": True},
                {"name": "category", "type": "select", "label": "Category", "required": True, "options": CATEGORIES},
                {
                    "name": "notes",
                    "type": "textarea",
                    "label": "Notes",
                    "rows": 3,
                    "max_length": 2000,
                    "placeholder": "Receipt #, tax, payment terms, or memo...",
                },
            ],
            "values": vals,
            "line_items": {
                "title": "Line items",
                "columns": [
                    {"key": "description", "label": "Description", "type": "text"},
                    {"key": "qty", "label": "Qty", "type": "number"},
                    {"key": "unit_price", "label": "Unit price", "type": "number"},
                    {"key": "amount", "label": "Amount", "type": "number"},
                ],
                "rows": line_items,
                "allow_add": True,
                "allow_remove": True,
                "sum_column": "amount",
                "sum_target_field": "amount",
            },
            "preview_text": raw_text[:4000] if raw_text.strip() else None,
            "meta": {"source": source_name},
        }
    }


def handle_commit(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    commit_path = os.environ.get("BOLT_ACCEPT_COMMIT_JSON", "")
    if not commit_path or not os.path.exists(commit_path):
        raise SystemExit("BOLT_ACCEPT_COMMIT_JSON missing")
    payload = json.loads(Path(commit_path).read_text(encoding="utf-8"))
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    meta_source = str((payload.get("meta") or {}).get("source") or "ingest")

    kind = payload.get("kind")
    if kind == "form":
        vals = payload.get("values") or {}
        amt = parse_amount(vals.get("amount")) or 0.0
        cur = conn.execute(
            "INSERT INTO expenses (spent_on, merchant, category, amount, notes, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                normalize_date(str(vals.get("date") or "")),
                str(vals.get("merchant") or "Expense")[:80],
                str(vals.get("category") or "Other"),
                amt,
                str(vals.get("notes") or "")[:2000],
                meta_source,
                now,
            ),
        )
        expense_id = cur.lastrowid
        for li in payload.get("line_items") or []:
            cells = li.get("cells") or {}
            desc = str(cells.get("description") or "").strip()[:120]
            li_amt = parse_amount(cells.get("amount"))
            if not desc and li_amt is None:
                continue
            qty_val = parse_amount(cells.get("qty"))
            unit_p = parse_amount(cells.get("unit_price"))
            conn.execute(
                "INSERT INTO expense_items (expense_id, description, qty, unit_price, amount) VALUES (?, ?, ?, ?, ?)",
                (
                    expense_id,
                    desc or "Line item",
                    qty_val if qty_val is not None else 1.0,
                    unit_p if unit_p is not None else (li_amt or 0.0),
                    li_amt or 0.0,
                ),
            )
    elif kind == "table":
        for row in payload.get("rows") or []:
            cells = row.get("cells") or {}
            amt = parse_amount(cells.get("amount")) or 0.0
            conn.execute(
                "INSERT INTO expenses (spent_on, merchant, category, amount, notes, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    normalize_date(str(cells.get("date") or "")),
                    str(cells.get("merchant") or "Expense")[:80],
                    str(cells.get("category") or "Other"),
                    amt,
                    str(cells.get("notes") or "")[:2000],
                    meta_source,
                    now,
                ),
            )
    else:
        raise SystemExit(f"Unsupported commit kind: {kind!r}")
    conn.commit()
    return build_view_rows(conn, "overview")


def build_view_rows(conn: sqlite3.Connection, view: str) -> list[dict[str, Any]]:
    settings = get_settings()
    currency = settings["currency"]
    budget = settings["monthly_budget"]
    this_month = dt.date.today().strftime("%Y-%m")

    all_rows = conn.execute("SELECT * FROM expenses ORDER BY spent_on DESC, id DESC").fetchall()
    month_rows = [r for r in all_rows if str(r["spent_on"]).startswith(this_month)]
    month_total = round(sum(float(r["amount"]) for r in month_rows), 2)
    all_total = round(sum(float(r["amount"]) for r in all_rows), 2)

    by_cat: dict[str, float] = {}
    for r in month_rows or all_rows:
        c = str(r["category"])
        by_cat[c] = round(by_cat.get(c, 0.0) + float(r["amount"]), 2)
    sorted_cats = sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)

    if view == "chart":
        if not sorted_cats:
            return [
                {
                    "id": "empty-chart",
                    "title": "No expenses logged yet",
                    "subtitle": "Drop a receipt image, PDF, or CSV onto =expense-v2 to start",
                    "label": "None",
                    "value": 0,
                }
            ]
        return [
            {
                "id": f"cat-bar-{cat}",
                "title": f"{cat}: {currency} {amt:.2f}",
                "subtitle": f"{round((amt / month_total) * 100) if month_total else 0}% of spend",
                "label": cat,
                "value": amt,
            }
            for cat, amt in sorted_cats
        ]

    if view == "categories":
        if not sorted_cats:
            return [{"id": "empty-cat", "title": "No category data yet", "subtitle": "Drop or paste a receipt to categorize"}]
        return [
            {
                "id": f"cat-{cat}",
                "title": cat,
                "subtitle": f"{currency} {amt:.2f}",
                "kpi_label": cat,
                "kpi_value": amt,
                "kpi_unit": currency,
                "kpi_max": budget if budget > 0 else "",
                "kpi_note": "Monthly spend",
                "kpi_badge": f"{round((amt / max(month_total, 0.01)) * 100)}%",
            }
            for cat, amt in sorted_cats
        ]

    if view == "recent" or (view == "overview" and all_rows):
        items: list[dict[str, Any]] = []
        if view == "overview":
            remaining = round(budget - month_total, 2) if budget > 0 else 0.0
            items.append(
                {
                    "id": "kpi-month",
                    "title": f"This Month: {currency} {month_total:.2f}",
                    "subtitle": f"{len(month_rows)} transactions · Budget {currency} {budget:.0f}",
                    "kpi_label": "Spent This Month",
                    "kpi_value": month_total,
                    "kpi_unit": currency,
                    "kpi_max": budget if budget > 0 else "",
                    "trend": "down" if budget > 0 and month_total > budget else "up",
                    "kpi_note": f"{currency} {remaining:.2f} left" if budget > 0 else f"{len(month_rows)} logged",
                    "kpi_badge": "Over" if budget > 0 and month_total > budget else "On track",
                    "kpi_foot": f"{len(all_rows)} total logged",
                }
            )
            if sorted_cats:
                top_cat, top_amt = sorted_cats[0]
                items.append(
                    {
                        "id": "kpi-top-cat",
                        "title": f"Top Category: {top_cat}",
                        "subtitle": f"{currency} {top_amt:.2f}",
                        "kpi_label": "Top Category",
                        "kpi_value": top_amt,
                        "kpi_unit": currency,
                        "kpi_note": top_cat,
                        "kpi_badge": f"{round((top_amt / max(month_total or all_total, 0.01)) * 100)}%",
                        "kpi_foot": "Current period",
                    }
                )
        items_by_expense: dict[int, list[sqlite3.Row]] = {}
        for item_row in conn.execute("SELECT * FROM expense_items ORDER BY id ASC").fetchall():
            items_by_expense.setdefault(int(item_row["expense_id"]), []).append(item_row)

        for r in all_rows[:30]:
            amt_str = f"{currency} {float(r['amount']):.2f}"
            row_items = items_by_expense.get(int(r["id"]), [])
            sub_parts = [str(r["spent_on"]), str(r["category"])]
            if row_items:
                sub_parts.append(f"{len(row_items)} {'item' if len(row_items) == 1 else 'items'}")
            body_parts: list[str] = []
            if row_items:
                body_parts.append("Line items:")
                for it in row_items:
                    qty_s = _fmt_num(float(it["qty"]))
                    unit_s = f"{float(it['unit_price']):.2f}"
                    amt_s = f"{currency} {float(it['amount']):.2f}"
                    body_parts.append(f"- {it['description']} ({qty_s} x {unit_s} = {amt_s})")
            if str(r["notes"]).strip():
                if body_parts:
                    body_parts.append("")
                body_parts.append(str(r["notes"]).strip())
            if not body_parts:
                body_parts.append(f"Logged from {r['source']}")
            items.append(
                {
                    "id": f"exp-{r['id']}",
                    "title": f"{r['merchant']} - {amt_str}",
                    "subtitle": " · ".join(sub_parts),
                    "f1": r["spent_on"],
                    "f2": r["category"],
                    "f3": amt_str,
                    "f4": r["source"],
                    "body": "\n".join(body_parts),
                    "copy_text": f"{r['spent_on']} | {r['merchant']} | {r['category']} | {amt_str}",
                    "kpi_label": r["category"],
                    "kpi_value": round(float(r["amount"]), 2),
                    "kpi_unit": currency,
                    "kpi_note": r["merchant"],
                }
            )
        return items

    return [
        {
            "id": "empty-expense-v2",
            "title": "No expenses saved yet",
            "subtitle": "Drop a receipt image, PDF, or bank CSV here to review and save",
            "kpi_label": "Spent This Month",
            "kpi_value": 0,
            "kpi_unit": currency,
            "kpi_max": budget if budget > 0 else "",
            "kpi_note": "Ready for receipt drop",
            "kpi_badge": "Empty",
            "kpi_foot": "Private SQLite store",
        }
    ]


def main() -> None:
    stage = os.environ.get("BOLT_ACCEPT_STAGE", "").strip()
    if stage == "ingest":
        print(json.dumps(handle_ingest()))
        return

    conn = connect_db()
    try:
        if stage == "commit":
            print(json.dumps(handle_commit(conn)))
            return
        view = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else "overview"
        print(json.dumps(build_view_rows(conn, view)))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
