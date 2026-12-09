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
    settings_json: dict[str, Any] = {}
    raw_json = os.environ.get("BOLT_APP_SETTINGS_JSON", "").strip()
    if raw_json:
        try:
            loaded = json.loads(raw_json)
            if isinstance(loaded, dict):
                settings_json = loaded
        except ValueError:
            settings_json = {}

    currency = (
        os.environ.get("BOLT_SETTING_CURRENCY")
        or str(settings_json.get("currency") or "")
        or "USD"
    ).strip() or "USD"
    default_cat = (
        os.environ.get("BOLT_SETTING_DEFAULT_CATEGORY")
        or str(settings_json.get("default_category") or "")
        or "Other"
    ).strip() or "Other"
    if default_cat not in CATEGORIES:
        default_cat = "Other"
    raw_budget = (
        os.environ.get("BOLT_SETTING_MONTHLY_BUDGET")
        or str(settings_json.get("monthly_budget") or "")
        or "2000"
    )
    try:
        budget = float(raw_budget)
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
    s = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", raw.strip(), flags=re.IGNORECASE)
    s = re.sub(r",\s*", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    for fmt in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%m.%d.%Y",
        "%m/%d/%y",
        "%d/%m/%y",
        "%b %d %Y",
        "%B %d %Y",
        "%d %b %Y",
        "%d %B %Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%b %d %y",
        "%d %b %y",
    ):
        try:
            return dt.datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return dt.date.today().strftime("%Y-%m-%d")


def parse_amount(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return round(float(raw), 2)
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or "/" in s:
        return None
    cleaned = re.sub(r"[^0-9.\-]", "", s)
    if not cleaned or cleaned.count(".") > 1 or cleaned in ("-", ".", "-."):
        return None
    try:
        val = float(cleaned)
        return round(abs(val), 2)
    except ValueError:
        return None


def _parse_json_object(raw_out: str) -> dict[str, Any] | None:
    s = raw_out.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        parsed = json.loads(s)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = s.find("{")
    end = s.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(s[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


def try_local_ai_extract(text: str) -> dict[str, Any] | None:
    url = os.environ.get("BOLT_CAPABILITY_URL", "").strip()
    token = os.environ.get("BOLT_CAPABILITY_TOKEN", "").strip()
    if not url or not token or not text.strip():
        return None
    prompt = (
        "Extract receipt fields as strict JSON with keys: merchant (string), "
        "date (YYYY-MM-DD), amount (grand total decimal string), category "
        "(one of Meals, Travel, Groceries, Software, Utilities, Shopping, Other), "
        "notes (receipt #, P.O., tax, payment terms, or memo), and line_items "
        "(list of objects with description, qty, unit_price, amount)."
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
        with urllib.request.urlopen(req, timeout=14) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok") or not data.get("output"):
            return None
        return _parse_json_object(str(data["output"]))
    except (OSError, urllib.error.URLError, ValueError, json.JSONDecodeError):
        return None


_MERCHANT_SKIP_RE = re.compile(
    r"^(?:sales\s+receipt|receipt|invoice|tax\s+invoice|order\s+confirmation|sold\s+to|ship\s+to|bill\s+to|"
    r"receipt\s*#|invoice\s*#|order\s*#|receipt\s+date|invoice\s+date|order\s+date|p\.?\s*o\.?\s*#|"
    r"due\s+date|date|description|item|items|product|service|particulars|details|unit\s+price|"
    r"price|rate|qty|quantity|amount|subtotal|sub\s+total|sales\s+tax|tax|total|terms\s*&?\s*conditions)\b",
    re.IGNORECASE,
)
_ADDRESS_NOISE_RE = re.compile(
    r"(?:^\d+\s+[A-Za-z0-9 .#-]+\b(?:street|st\.?|avenue|ave\.?|road|rd\.?|lane|ln\.?|drive|dr\.?|boulevard|blvd\.?|way|court|ct\.?|square|sq\.?|place|pl\.?|parkway|pkwy\.?)$|"
    r",\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?\b|^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$|"
    r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$|^\d{1,2}\.\d{1,2}\.\d{2,4}$|"
    r"^(?:tel|phone|fax|www\.|https?://)|"
    r"^[$\u20ac\u00a3\u20b9]?\s*[0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?$)",
    re.IGNORECASE,
)
_BUSINESS_HINT_RE = re.compile(
    r"\b(?:inc\.?|llc|corp\.?|ltd\.?|co\.?|repair|coffee|cafe|market|store|shop|"
    r"restaurant|bakery|grocer|pharmacy|hotel|airlines?|services?)\b",
    re.IGNORECASE,
)
_SUMMARY_OR_HEADER_RE = re.compile(
    r"^(?:subtotal|sub\s+total|sub-total|sales\s+tax|vat\b|gst\b|hst\b|tax\b|tip\b|gratuity\b|"
    r"discount\b|shipping\b|delivery\b|freight\b|total\b|grand\s+total|receipt\s+total|"
    r"invoice\s+total|order\s+total|sales\s+receipt|amount\s+due|amount\s+paid|balance\s+due|"
    r"description\b|unit\s+price\b|qty\b|quantity\b|amount\b|sold\s+to\b|ship\s+to\b|bill\s+to\b|"
    r"receipt\s*#|invoice\s*#|order\s*#|p\.?\s*o\.?\s*#|due\s+date|receipt\s+date|invoice\s+date|"
    r"terms\b|payment\b|visa\b|mastercard\b|amex\b|debit\b|credit\s+card\b|change\b|cash\b|"
    r"thank\s+you\b|please\s+make\s+checks)",
    re.IGNORECASE,
)


def _is_logo_line(s: str) -> bool:
    t = s.strip()
    return len(t.split()) == 1 and len(t) <= 12 and t.isalpha() and t.isupper()


def _pick_merchant(lines: list[str], ai_merchant: str) -> str:
    if ai_merchant and not _MERCHANT_SKIP_RE.match(ai_merchant):
        return ai_merchant[:80]

    candidates: list[str] = []
    logo_fallbacks: list[str] = []
    skip_party_block = 0
    for raw_ln in lines[:25]:
        low_full = raw_ln.lower().strip()
        if re.match(r"^(?:sold|ship|bill)\s+to\b", low_full):
            skip_party_block = 3
            continue
        segments = [seg.strip() for seg in re.split(r"\t+|\s{2,}", raw_ln) if seg.strip()]
        if skip_party_block > 0:
            skip_party_block -= 1
            for seg in segments:
                if _BUSINESS_HINT_RE.search(seg) and not _MERCHANT_SKIP_RE.match(seg) and not _ADDRESS_NOISE_RE.match(seg):
                    candidates.append(seg[:80])
            continue
        for seg in segments:
            if _MERCHANT_SKIP_RE.match(seg) or _ADDRESS_NOISE_RE.match(seg):
                continue
            if not any(c.isalpha() for c in seg):
                continue
            if _is_logo_line(seg):
                logo_fallbacks.append(seg[:80])
                continue
            candidates.append(seg[:80])

    for cand in candidates:
        if _BUSINESS_HINT_RE.search(cand):
            return cand
    if candidates:
        return candidates[0]
    if logo_fallbacks:
        return logo_fallbacks[0]
    return ai_merchant[:80] if ai_merchant else (lines[0][:80] if lines else "Receipt")


def _extract_stacked_field_map(text: str) -> dict[str, str]:
    """Pair columnar-OCR stacked label headers (e.g. RECEIPT # / P.O. #) with stacked values."""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
    label_re = re.compile(
        r"^(receipt\s*#|invoice\s*#|receipt\s+date|invoice\s+date|order\s+date|p\.?\s*o\.?\s*#|due\s+date)\s*[:\-]?$",
        re.IGNORECASE,
    )
    out: dict[str, str] = {}
    i = 0
    while i < len(lines):
        if not label_re.match(lines[i]):
            i += 1
            continue
        labels: list[str] = []
        j = i
        while j < len(lines) and label_re.match(lines[j]):
            labels.append(lines[j].lower())
            j += 1
        vals = lines[j : j + len(labels)]
        if len(vals) == len(labels) and all(re.search(r"\d", v) for v in vals):
            for lbl, val in zip(labels, vals):
                if "p.o" in lbl or re.match(r"p\.\s*o", lbl):
                    out.setdefault("po", val)
                elif "receipt" in lbl and "#" in lbl:
                    out.setdefault("receipt", val)
                elif "invoice" in lbl and "#" in lbl:
                    out.setdefault("receipt", val)
        i = j + 1
    return out


def _extract_receipt_notes(text: str, ai_notes: str) -> str:
    notes_parts: list[str] = []
    if ai_notes.strip():
        notes_parts.append(ai_notes.strip())

    stacked = _extract_stacked_field_map(text)
    id_specs = (
        ("receipt", r"(?:receipt\s*#|invoice\s*#)", "Receipt #"),
        ("po", r"(?:p\.?\s*o\.?\s*#)", "P.O.# "),
    )
    for key, label_pat, prefix in id_specs:
        val = ""
        m_same = re.search(rf"{label_pat}[ \t]*[:\-]?[ \t]*([A-Za-z0-9\-/]+)", text, flags=re.IGNORECASE)
        if m_same and re.search(r"\d", m_same.group(1)):
            val = m_same.group(1)
        elif key in stacked:
            val = stacked[key]
        else:
            m_cross = re.search(rf"{label_pat}\s*[:\-]?\s*([A-Za-z0-9\-/]+)", text, flags=re.IGNORECASE)
            if m_cross and re.search(r"\d", m_cross.group(1)):
                val = m_cross.group(1)
        if val:
            val = re.sub(r"\s+", " ", val).strip()
            line = f"{prefix}{val}".strip()
            if line and line.lower() not in "\n".join(notes_parts).lower():
                notes_parts.append(line)

    for pat in (
        r"(?:^|\n)[ \t]*((?:sales\s+tax|tax|vat|gst|hst)\b[^\n]{0,30}[0-9]+(?:\.[0-9]{2})?)",
        r"(payment\s+is\s+due[^\n]{0,60})",
    ):
        m = re.search(pat, text, flags=re.IGNORECASE)
        if not m:
            continue
        line = re.sub(r"\s+", " ", m.group(1)).strip()
        if line and line.lower() not in "\n".join(notes_parts).lower():
            notes_parts.append(line)

    return "\n".join(notes_parts)[:2000]


def _fmt_num(val: float | None) -> str:
    if val is None:
        return ""
    if val.is_integer():
        return str(int(val))
    return f"{val:.2f}".rstrip("0").rstrip(".")


_PURE_NUM_RE = re.compile(r"^[$\u20ac\u00a3\u20b9]?\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)$")
_HEADER_ALIASES: dict[str, set[str]] = {
    "description": {"description", "item", "items", "product", "service", "particulars", "details", "item description"},
    "qty": {"qty", "qty.", "quantity", "count", "units", "hrs", "hours"},
    "unit_price": {"unit price", "price", "rate", "unit cost", "each"},
    "amount": {"amount", "total", "line total", "ext", "extended", "subtotal"},
}


def _match_header_role(line: str) -> str | None:
    low = re.sub(r"[:|]+$", "", line.strip().lower()).strip()
    for role, aliases in _HEADER_ALIASES.items():
        if low in aliases:
            return role
    return None


def _is_non_item_desc(desc: str) -> bool:
    s = desc.strip()
    if not s or not any(c.isalpha() for c in s):
        return True
    if _SUMMARY_OR_HEADER_RE.match(s) or _ADDRESS_NOISE_RE.match(s) or _MERCHANT_SKIP_RE.match(s):
        return True
    if re.search(r"\b(?:street|st\.?|avenue|ave\.?|road|rd\.?|lane|ln\.?|drive|dr\.?|boulevard|blvd\.?)\b", s, re.IGNORECASE):
        if re.match(r"^\d+\s+", s):
            return True
    if re.match(r"^.*\s[A-Z]{2}\s+\d{5}(?:-\d{4})?$", s):
        return True
    return False


def _make_item_row(idx: int, desc: str, qty_val: float | None, unit_p: float | None, amt: float | None) -> dict[str, Any]:
    q = qty_val if qty_val is not None and qty_val > 0 else 1.0
    u = unit_p
    a = amt
    if a is None and u is not None:
        a = round(u * q, 2)
    if u is None and a is not None:
        u = round(a / q, 2) if q > 0 else a
    return {
        "id": f"item-{idx}",
        "cells": {
            "description": re.sub(r"[\s\-:|/]+$", "", re.sub(r"\s+", " ", desc).strip())[:120],
            "qty": _fmt_num(q),
            "unit_price": f"{u:.2f}" if u is not None else "",
            "amount": f"{a:.2f}" if a is not None else "",
        },
        "selected": True,
    }


def _infer_unit_qty(unit_p: float, amt: float) -> float:
    if unit_p > 0 and amt >= unit_p:
        est = round(amt / unit_p)
        if est >= 1 and abs(est * unit_p - amt) <= 0.02:
            return float(est)
    return 1.0


def _assign_record_numbers(
    nums: list[tuple[float, bool]],
    num_order: list[str],
) -> tuple[float | None, float | None, float | None]:
    """Map numeric tokens in a table record to `(qty, unit_price, amount)` using column order."""
    if not nums:
        return None, None, None
    if len(nums) >= 3 and len(num_order) >= 3:
        vals = [n[0] for n in nums[:3]]
        mapped = {role: vals[i] for i, role in enumerate(num_order[:3])}
        return mapped.get("qty"), mapped.get("unit_price"), mapped.get("amount")
    if len(nums) == 2:
        has_qty = "qty" in num_order
        has_unit = "unit_price" in num_order
        has_amt = "amount" in num_order
        # Two decimal numbers in a table with unit_price + amount are (unit_price, amount), not qty.
        if has_unit and has_amt and (not has_qty or (nums[0][1] and nums[1][1])):
            return _infer_unit_qty(nums[0][0], nums[1][0]), nums[0][0], nums[1][0]
        # If the first number looks like an integer quantity and second has decimals, assign qty & amount/unit
        if has_qty and not nums[0][1] and nums[1][1]:
            return nums[0][0], nums[1][0], nums[1][0]
        if has_qty and has_amt:
            return nums[0][0], None, nums[1][0]
        return 1.0, nums[0][0], nums[1][0]
    return 1.0, nums[0][0], nums[0][0]


def _coalesce_descriptions(descs: list[str], target_count: int) -> list[str]:
    out = list(descs)
    while len(out) > target_count and target_count > 0:
        merged_idx = -1
        for i in range(len(out) - 1):
            prev_words = out[i].split()
            nxt_words = out[i + 1].split()
            last_prev = prev_words[-1].lower() if prev_words else ""
            if (
                len(nxt_words) == 1
                or (out[i + 1] and out[i + 1][0].islower())
                or last_prev in {"the", "and", "or", "of", "with", "for", "in", "on", "to", "a", "an", "-", "&", "/"}
            ):
                merged_idx = i
                break
        if merged_idx < 0:
            break
        out[merged_idx] = f"{out[merged_idx]} {out[merged_idx + 1]}".strip()
        out.pop(merged_idx + 1)
    return out


def parse_receipt_line_items(
    text: str, ai_items: Any = None
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    if isinstance(ai_items, list) and ai_items:
        for item in ai_items:
            if not isinstance(item, dict):
                continue
            desc = str(item.get("description") or item.get("name") or "").strip()
            amt = parse_amount(item.get("amount"))
            unit_p = parse_amount(item.get("unit_price"))
            qty_val = parse_amount(item.get("qty", 1))
            if not desc and amt is None:
                continue
            rows.append(_make_item_row(len(rows) + 1, desc, qty_val, unit_p, amt))
        if rows:
            return rows[:50]

    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]

    # Detect header positions first so multi-line or columnar tables aren't partially hijacked.
    col_markers: dict[str, int] = {}
    for i, ln in enumerate(lines):
        role = _match_header_role(ln)
        if not role:
            continue
        # Prefer explicit "amount" header over standalone "total" when both appear in columnar OCR.
        if role not in col_markers or (role == "amount" and ln.strip().lower() == "amount"):
            col_markers[role] = i

    single_header_idx = -1
    single_header_cols: list[str] = []
    if len(col_markers) < 2:
        for i, ln in enumerate(lines):
            found = []
            for pat, role in (
                (r"\b(?:qty|quantity|count|units|hrs|hours)\b", "qty"),
                (r"\b(?:description|item|items|product|service|particulars|details)\b", "description"),
                (r"\b(?:unit\s+price|unit\s+cost|price|rate)\b", "unit_price"),
                (r"\b(?:amount|line\s+total|extended|total)\b", "amount"),
            ):
                m = re.search(pat, ln, re.IGNORECASE)
                if m:
                    found.append((m.start(), role))
            found.sort()
            if any(r == "description" for _, r in found) and any(r == "amount" for _, r in found):
                single_header_idx = i
                single_header_cols = [r for _, r in found]
                break

    # Strategy 1: single-line items (supports any column order: qty-first, desc-first, qty x price, desc amount),
    # plus vertically misaligned split-row pairing inside an explicit table header.
    single_rows: list[dict[str, Any]] = []
    money = r"[$\u20ac\u00a3\u20b9]?\s*([0-9]+(?:,[0-9]{3})*\.[0-9]{2})"
    scan_start = single_header_idx + 1 if single_header_idx >= 0 else 0
    in_table = single_header_idx >= 0
    num_order_tbl = [c for c in single_header_cols if c != "description"]
    pending_desc: str | None = None
    pending_nums: list[tuple[float, bool]] | None = None
    pure_num_tok_re = re.compile(r"^[$\u20ac\u00a3\u20b9]?[0-9]+(?:,[0-9]{3})*(?:\.[0-9]{1,2})?$")

    def append_dangling_continuation() -> None:
        nonlocal pending_desc
        if pending_desc and single_rows and len(pending_desc.split()) <= 2:
            prev_cells = single_rows[-1]["cells"]
            prev_cells["description"] = f"{prev_cells['description']} {pending_desc}".strip()[:120]
        pending_desc = None

    for ln in lines[scan_start:]:
        if _SUMMARY_OR_HEADER_RE.match(ln):
            if pending_desc and pending_nums:
                q_val, u_val, a_val = _assign_record_numbers(pending_nums, num_order_tbl)
                single_rows.append(_make_item_row(len(single_rows) + 1, pending_desc, q_val, u_val, a_val))
                pending_desc = None
                pending_nums = None
            elif pending_desc and single_rows:
                append_dangling_continuation()
            if single_rows:
                break
            continue
        if _ADDRESS_NOISE_RE.match(ln) and not (in_table and pure_num_tok_re.match(ln)):
            continue

        matched_row: tuple[str, float | None, float | None, float | None] | None = None

        # 1a: <qty>[x] <desc> <unit_price> <amount>
        m_qdua = re.match(rf"^([0-9]+(?:\.[0-9]+)?)\s*[xX]?\s+(.+?)\s+{money}\s+{money}$", ln)
        if m_qdua:
            q_val = parse_amount(m_qdua.group(1))
            desc = m_qdua.group(2).strip()
            u_val = parse_amount(m_qdua.group(3))
            a_val = parse_amount(m_qdua.group(4))
            if not _is_non_item_desc(desc) and a_val is not None:
                matched_row = (desc, q_val, u_val, a_val)

        # 1b: <desc> <unit_price> <qty> <amount>
        if matched_row is None:
            m_duqa = re.match(rf"^(.+?)\s+{money}\s+([0-9]+(?:\.[0-9]+)?)\s+{money}$", ln)
            if m_duqa:
                desc = m_duqa.group(1).strip()
                u_val = parse_amount(m_duqa.group(2))
                q_val = parse_amount(m_duqa.group(3))
                a_val = parse_amount(m_duqa.group(4))
                if not _is_non_item_desc(desc) and a_val is not None:
                    matched_row = (desc, q_val, u_val, a_val)

        # 1c: <desc> <qty> [x|@] <unit_price> <amount>
        if matched_row is None:
            m_dxua = re.match(rf"^(.+?)\s+([0-9]+(?:\.[0-9]+)?)\s*[xX@]\s*{money}\s+{money}$", ln)
            if m_dxua:
                desc = m_dxua.group(1).strip()
                q_val = parse_amount(m_dxua.group(2))
                u_val = parse_amount(m_dxua.group(3))
                a_val = parse_amount(m_dxua.group(4))
                if not _is_non_item_desc(desc) and a_val is not None:
                    matched_row = (desc, q_val, u_val, a_val)

        # 1c2: <desc> <unit_price> <amount> (QTY omitted or missed by OCR)
        if matched_row is None:
            m_dua = re.match(rf"^(.+?)\s+{money}\s+{money}$", ln)
            if m_dua:
                desc = m_dua.group(1).strip()
                u_val = parse_amount(m_dua.group(2))
                a_val = parse_amount(m_dua.group(3))
                if not _is_non_item_desc(desc) and u_val is not None and a_val is not None:
                    matched_row = (desc, _infer_unit_qty(u_val, a_val), u_val, a_val)

        # 1d: <qty>[x] <desc> <amount>
        if matched_row is None:
            m_qda = re.match(rf"^([0-9]+(?:\.[0-9]+)?)\s*[xX]?\s+(.+?)\s+{money}$", ln)
            if m_qda:
                q_val = parse_amount(m_qda.group(1))
                desc = m_qda.group(2).strip()
                a_val = parse_amount(m_qda.group(3))
                if not _is_non_item_desc(desc) and a_val is not None:
                    matched_row = (desc, q_val, None, a_val)

        # 1e: <desc> <amount>
        if matched_row is None:
            m_da = re.match(rf"^(.+?)\s+{money}$", ln)
            if m_da:
                desc = m_da.group(1).strip()
                a_val = parse_amount(m_da.group(2))
                if not _is_non_item_desc(desc) and a_val is not None:
                    matched_row = (desc, 1.0, a_val, a_val)

        if matched_row is not None:
            append_dangling_continuation()
            pending_nums = None
            desc, q_val, u_val, a_val = matched_row
            single_rows.append(_make_item_row(len(single_rows) + 1, desc, q_val, u_val, a_val))
            continue

        if in_table:
            parts = ln.split()
            if 1 <= len(parts) <= 3 and all(pure_num_tok_re.match(p) for p in parts):
                parsed_nums: list[tuple[float, bool]] = []
                for p in parts:
                    v = parse_amount(p)
                    if v is not None:
                        parsed_nums.append((v, "." in p))
                if parsed_nums:
                    if pending_desc:
                        q_val, u_val, a_val = _assign_record_numbers(parsed_nums, num_order_tbl)
                        single_rows.append(_make_item_row(len(single_rows) + 1, pending_desc, q_val, u_val, a_val))
                        pending_desc = None
                        pending_nums = None
                    else:
                        pending_nums = parsed_nums
                    continue

            if not _is_non_item_desc(ln):
                if pending_nums:
                    q_val, u_val, a_val = _assign_record_numbers(pending_nums, num_order_tbl)
                    single_rows.append(_make_item_row(len(single_rows) + 1, ln, q_val, u_val, a_val))
                    pending_nums = None
                    pending_desc = None
                else:
                    if pending_desc and single_rows and len(pending_desc.split()) <= 2:
                        append_dangling_continuation()
                    pending_desc = ln
                continue

    if in_table and pending_desc and single_rows and len(pending_desc.split()) <= 2:
        append_dangling_continuation()

    # Strategy 2: Header-guided table (interleaved multi-line OR columnar Vision OCR blocks).
    header_rows: list[dict[str, Any]] = []
    if len(col_markers) >= 2 and "description" in col_markers and "amount" in col_markers:
        header_positions = sorted((pos, name) for name, pos in col_markers.items())
        # Consecutive headers mean an interleaved row table follows; separated headers mean columnar OCR blocks.
        headers_contiguous = (header_positions[-1][0] - header_positions[0][0]) <= len(header_positions) + 1

        if headers_contiguous:
            body_start = header_positions[-1][0] + 1
            num_order = [name for _, name in header_positions if name != "description"]
            expected_nums = max(1, len(num_order))
            cur_desc: list[str] = []
            cur_nums: list[tuple[float, bool]] = []

            def flush_record() -> None:
                nonlocal cur_desc, cur_nums
                if not cur_desc and not cur_nums:
                    return
                desc_text = " ".join(cur_desc).strip()
                if desc_text and not _is_non_item_desc(desc_text) and cur_nums:
                    q_val, u_val, a_val = _assign_record_numbers(cur_nums, num_order)
                    header_rows.append(_make_item_row(len(header_rows) + 1, desc_text, q_val, u_val, a_val))
                cur_desc = []
                cur_nums = []

            for raw_ln in lines[body_start:]:
                if _SUMMARY_OR_HEADER_RE.match(raw_ln):
                    flush_record()
                    break
                nm = _PURE_NUM_RE.match(raw_ln)
                if nm:
                    val = parse_amount(nm.group(1))
                    if val is not None:
                        has_dec = "." in nm.group(1)
                        # A completed record (has desc + decimal price or full numeric slots) flushes on next item number.
                        if cur_desc and (len(cur_nums) >= expected_nums or (not has_dec and any(d for _, d in cur_nums))):
                            flush_record()
                        cur_nums.append((val, has_dec))
                        continue
                # Non-numeric text line: if previous record already has all numbers & a description, start new record.
                if _is_non_item_desc(raw_ln):
                    continue
                if cur_desc and len(cur_nums) >= expected_nums:
                    flush_record()
                cur_desc.append(raw_ln)

            flush_record()
        else:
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

            raw_descs = [
                d
                for d in block_lines("description")
                if any(c.isalpha() for c in d) and not _is_non_item_desc(d) and not _is_logo_line(d)
            ]
            unit_prices = [x for x in (parse_amount(v) for v in block_lines("unit_price")) if x is not None]
            qtys = [x for x in (parse_amount(v) for v in block_lines("qty")) if x is not None]
            amts = [x for x in (parse_amount(v) for v in block_lines("amount")) if x is not None]
            if unit_prices and len(amts) > len(unit_prices) and len(raw_descs) <= len(unit_prices):
                amts = amts[: len(unit_prices)]
            descs = _coalesce_descriptions(raw_descs, len(amts)) if amts else raw_descs

            count = min(len(descs), len(amts)) if amts else len(descs)
            for i in range(count):
                unit_p = unit_prices[i] if i < len(unit_prices) else (amts[i] if i < len(amts) else None)
                qty_val = qtys[i] if (len(qtys) == count and i < len(qtys)) else 1.0
                amt_val = amts[i] if i < len(amts) else None
                if unit_p is None and amt_val is None:
                    continue
                if amt_val is not None and unit_p is not None and len(qtys) != count:
                    qty_val = _infer_unit_qty(unit_p, amt_val)
                header_rows.append(_make_item_row(len(header_rows) + 1, descs[i], qty_val, unit_p, amt_val))

    if len(header_rows) > len(single_rows):
        return header_rows[:50]
    if single_rows:
        return single_rows[:50]
    if header_rows:
        return header_rows[:50]

    # Strategy 3: Headerless multi-line thermal receipt pairs (<item text> followed by <price>).
    pair_rows: list[dict[str, Any]] = []
    pending_desc: str | None = None
    for ln in lines:
        if _SUMMARY_OR_HEADER_RE.match(ln):
            if pair_rows:
                break
            pending_desc = None
            continue
        pm = _PURE_NUM_RE.match(ln)
        if pm and pending_desc is not None and ("." in pm.group(1) or re.search(r"[$\u20ac\u00a3\u20b9]", ln)):
            val = parse_amount(pm.group(1))
            if val is not None and not _is_non_item_desc(pending_desc):
                pair_rows.append(_make_item_row(len(pair_rows) + 1, pending_desc, 1.0, val, val))
                pending_desc = None
                continue
        if _BUSINESS_HINT_RE.search(ln) or _ADDRESS_NOISE_RE.match(ln) or _is_non_item_desc(ln):
            pending_desc = None
            continue
        pending_desc = ln

    return pair_rows[:50]


def _extract_date_str(text: str, ai_date: str) -> str:
    if ai_date:
        return normalize_date(ai_date)
    date_token = (
        r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}"
        r"|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
        r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{2,4}"
        r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+\d{2,4}"
        r"|\d{1,2}-(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*-\d{2,4})"
    )
    labeled_date = re.search(
        rf"(?:receipt\s+date|invoice\s+date|order\s+date|transaction\s+date|purchase\s+date|(?<!due\s)date)\D{{0,20}}({date_token})",
        text,
        flags=re.IGNORECASE,
    )
    m = labeled_date or re.search(rf"\b({date_token})\b", text, flags=re.IGNORECASE)
    return normalize_date(m.group(1)) if m else dt.date.today().strftime("%Y-%m-%d")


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
    line_items = parse_receipt_line_items(text, ai.get("line_items"))

    curr = r"(?:[$\u20ac\u00a3\u20b9]|(?:USD|EUR|GBP|CAD|AUD|INR)\s*)"
    amt_pat = r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)"
    _cross_total_hdr_re = re.compile(r"\b(?:qty|quantity|description|unit\s+price|amount)\b", re.IGNORECASE)

    def _find_total_amount(label_re: str) -> float | None:
        same = re.findall(
            rf"{label_re}[^\n0-9$\u20ac\u00a3\u20b9]{{0,40}}(?:{curr})?[ \t]*{amt_pat}",
            text,
            flags=re.IGNORECASE,
        )
        if same:
            parsed = parse_amount(same[-1])
            if parsed is not None:
                return parsed
        for m in reversed(
            list(
                re.finditer(
                    rf"{label_re}([^0-9$\u20ac\u00a3\u20b9]{{0,40}}({curr})?\s*{amt_pat})",
                    text,
                    flags=re.IGNORECASE,
                )
            )
        ):
            gap = m.group(1)
            raw_num = m.group(3)
            has_curr = bool(m.group(2))
            has_dec = bool(re.search(r"\.\d{2}$", raw_num))
            if _cross_total_hdr_re.search(gap):
                continue
            if not (has_curr or has_dec):
                continue
            parsed = parse_amount(raw_num)
            if parsed is not None:
                return parsed
        return None

    amount_val: float | None = parse_amount(ai.get("amount"))
    if amount_val is None:
        amount_val = _find_total_amount(
            r"(?:sales\s+receipt\s+total|receipt\s+total|grand\s+total|invoice\s+total|"
            r"order\s+total|total\s+due|amount\s+due|amount\s+paid|balance\s+due|net\s+total)"
        )
    if amount_val is None:
        amount_val = _find_total_amount(r"(?<!sub)\btotal\b")
    if amount_val is None:
        any_money = re.findall(r"[$\u20ac\u00a3\u20b9]\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", text)
        nums = [parse_amount(x) for x in any_money]
        valid_nums = [n for n in nums if n is not None]
        if valid_nums:
            amount_val = max(valid_nums)
    if amount_val is None and line_items:
        item_sum = sum(
            v for v in (parse_amount(li.get("cells", {}).get("amount")) for li in line_items) if v is not None
        )
        if item_sum > 0:
            amount_val = round(item_sum, 2)

    date_str = _extract_date_str(text, str(ai.get("date") or ""))
    ai_cat = str(ai.get("category") or "")
    cat = ai_cat if ai_cat in CATEGORIES else guess_category(text, default_cat)
    notes = _extract_receipt_notes(text, str(ai.get("notes") or ""))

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
    has_pasted_text = bool(str(intake.get("text") or "").strip())
    files = intake.get("files") or []
    has_tabular_file = any(
        str(f.get("name") or "").lower().endswith((".csv", ".tsv", ".txt"))
        or str(f.get("mime") or "").lower().startswith("text/")
        for f in files
    )
    allow_csv = has_pasted_text or not files or has_tabular_file
    csv_rows = try_parse_csv_rows(raw_text, settings["default_category"]) if (raw_text and allow_csv) else None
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
            "read_only": True,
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
