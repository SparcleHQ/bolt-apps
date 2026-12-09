from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parents[2] / "examples" / "expense-v2" / "scripts" / "expense-v2__app.py"


class ExpenseV2Tests(unittest.TestCase):
    def _run(self, env_extra: dict[str, str], args: list[str] | None = None) -> Any:
        env = dict(os.environ)
        env.update(env_extra)
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), *(args or ["overview", "-"])],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def test_receipt_ingest_form_commit_and_dashboard_views(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            intake = td_path / "intake.json"
            intake.write_text(
                json.dumps(
                    {
                        "stage": "ingest",
                        "files": [
                            {
                                "name": "receipt.png",
                                "path": str(td_path / "receipt.png"),
                                "mime": "image/png",
                                "size_bytes": 100,
                                "extracted_text": "BLUE BOTTLE COFFEE\n2026-12-08\nLatte 6.50\nTOTAL $6.50\n",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            ingest_out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_SETTING_CURRENCY": "USD",
                    "BOLT_SETTING_MONTHLY_BUDGET": "1500",
                    "BOLT_ACCEPT_STAGE": "ingest",
                    "BOLT_ACCEPT_FILES_JSON": str(intake),
                }
            )
            review = ingest_out["review"]
            self.assertEqual(review["kind"], "form")
            self.assertEqual(review["values"]["merchant"], "BLUE BOTTLE COFFEE")
            self.assertEqual(review["values"]["amount"], "6.50")
            self.assertEqual(review["values"]["category"], "Meals")

            commit_file = td_path / "commit.json"
            commit_file.write_text(
                json.dumps(
                    {
                        "kind": "form",
                        "values": {
                            "merchant": "Blue Bottle Coffee",
                            "amount": "6.50",
                            "date": "2026-12-08",
                            "category": "Meals",
                            "notes": "Morning coffee",
                        },
                        "meta": {"source": "receipt.png"},
                    }
                ),
                encoding="utf-8",
            )
            commit_out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_SETTING_CURRENCY": "USD",
                    "BOLT_SETTING_MONTHLY_BUDGET": "1500",
                    "BOLT_ACCEPT_STAGE": "commit",
                    "BOLT_ACCEPT_COMMIT_JSON": str(commit_file),
                }
            )
            rows = commit_out
            self.assertIsInstance(rows, list)
            self.assertTrue(any(r["id"] == "kpi-month" and r["kpi_value"] == 6.5 for r in rows))
            self.assertTrue(any("Blue Bottle Coffee" in r["title"] for r in rows))

            chart_out = self._run({"BOLT_APP_DATA_DIR": str(app_data)}, ["chart", "-"])
            self.assertEqual(chart_out[0]["label"], "Meals")
            self.assertEqual(chart_out[0]["value"], 6.5)

    def test_csv_ingest_table_and_batch_commit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            csv_file = td_path / "bank.csv"
            csv_file.write_text(
                "Date,Merchant,Amount\n2026-12-01,Trader Joe's,48.20\n2026-12-02,Uber Trip,19.80\n",
                encoding="utf-8",
            )
            intake = td_path / "intake.json"
            intake.write_text(
                json.dumps(
                    {
                        "stage": "ingest",
                        "files": [
                            {
                                "name": "bank.csv",
                                "path": str(csv_file),
                                "mime": "text/csv",
                                "size_bytes": csv_file.stat().st_size,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            ingest_out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_ACCEPT_STAGE": "ingest",
                    "BOLT_ACCEPT_FILES_JSON": str(intake),
                }
            )
            review = ingest_out["review"]
            self.assertEqual(review["kind"], "table")
            self.assertEqual(len(review["rows"]), 2)
            self.assertEqual(review["rows"][0]["cells"]["category"], "Groceries")
            self.assertEqual(review["rows"][1]["cells"]["category"], "Travel")

            commit_file = td_path / "commit.json"
            commit_file.write_text(
                json.dumps(
                    {
                        "kind": "table",
                        "rows": [{"id": r["id"], "cells": r["cells"]} for r in review["rows"]],
                        "meta": {"source": "bank.csv"},
                    }
                ),
                encoding="utf-8",
            )
            commit_out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_ACCEPT_STAGE": "commit",
                    "BOLT_ACCEPT_COMMIT_JSON": str(commit_file),
                }
            )
            month_row = next(r for r in commit_out if r["id"] == "kpi-month")
            self.assertEqual(month_row["kpi_value"], 68.0)

    def test_east_repair_receipt_tabular_and_columnar_ocr_line_items_and_notes(self) -> None:
        tabular_ocr = (
            "SALES RECEIPT\n"
            "SOLD TO\nJohn Smith\n2 Court Square\nNew York, NY 12210\n"
            "SHIP TO\nJohn Smith\n3787 Pineview Drive\nCambridge, MA 12210\n"
            "RECEIPT # US-001\nRECEIPT DATE 11/02/2019\nP.O.# 2312/2019\nDUE DATE 26/02/2019\n"
            "East Repair Inc.\n1912 Harvest Lane\nNew York, NY 12210\n"
            "DESCRIPTION UNIT PRICE QTY AMOUNT\n"
            "Front and rear brake cables 100.00 1 100.00\n"
            "New set of pedal arms 15.00 2 30.00\n"
            "Labor 3hrs 5.00 3 15.00\n"
            "SUBTOTAL 145.00\n"
            "Sales Tax 6.25% 9.06\n"
            "SALES RECEIPT TOTAL $154.06\n"
            "Payment is due within 15 days\n"
        )
        columnar_ocr = (
            "SALES RECEIPT\n"
            "SOLD TO\nJohn Smith\n2 Court Square\nNew York, NY 12210\n"
            "RECEIPT #\nUS-001\nRECEIPT DATE\n11/02/2019\nP.O.#\n2312/2019\nDUE DATE\n26/02/2019\n"
            "East Repair Inc.\n1912 Harvest Lane\nNew York, NY 12210\n"
            "DESCRIPTION\nFront and rear brake cables\nNew set of pedal arms\nLabor 3hrs\n"
            "UNIT PRICE\n100.00\n15.00\n5.00\n"
            "QTY\n1\n2\n3\n"
            "AMOUNT\n100.00\n30.00\n15.00\n"
            "SUBTOTAL\n145.00\nSales Tax 6.25%\n9.06\nSALES RECEIPT TOTAL\n$154.06\n"
            "Payment is due within 15 days\n"
        )
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            for idx, ocr_text in enumerate((tabular_ocr, columnar_ocr)):
                intake = td_path / f"intake-{idx}.json"
                intake.write_text(
                    json.dumps(
                        {
                            "stage": "ingest",
                            "files": [
                                {
                                    "name": f"receipt-{idx}.png",
                                    "path": str(td_path / f"receipt-{idx}.png"),
                                    "mime": "image/png",
                                    "size_bytes": 100,
                                    "extracted_text": ocr_text,
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                out = self._run(
                    {
                        "BOLT_APP_DATA_DIR": str(app_data),
                        "BOLT_ACCEPT_STAGE": "ingest",
                        "BOLT_ACCEPT_FILES_JSON": str(intake),
                    }
                )
                review = out["review"]
                self.assertEqual(review["values"]["merchant"], "East Repair Inc.")
                self.assertEqual(review["values"]["amount"], "154.06")
                self.assertEqual(review["values"]["date"], "2019-11-02")
                self.assertIn("US-001", review["values"]["notes"])
                notes_field = next(f for f in review["fields"] if f["name"] == "notes")
                self.assertEqual(notes_field["type"], "textarea")
                self.assertEqual(notes_field["max_length"], 2000)
                li_rows = review["line_items"]["rows"]
                self.assertEqual(len(li_rows), 3)
                self.assertEqual(li_rows[0]["cells"]["description"], "Front and rear brake cables")
                self.assertEqual(li_rows[1]["cells"]["amount"], "30.00")
                self.assertEqual(li_rows[2]["cells"]["description"], "Labor 3hrs")

    def test_manual_new_ingest_and_commit_with_line_items_and_long_notes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            intake = td_path / "intake.json"
            intake.write_text(
                json.dumps(
                    {
                        "stage": "ingest",
                        "files": [
                            {
                                "name": "manual.txt",
                                "path": str(td_path / "manual.txt"),
                                "mime": "text/plain",
                                "size_bytes": 0,
                            }
                        ],
                        "text": "",
                    }
                ),
                encoding="utf-8",
            )
            manual_out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_ACCEPT_STAGE": "ingest",
                    "BOLT_ACCEPT_FILES_JSON": str(intake),
                }
            )
            review = manual_out["review"]
            self.assertEqual(review["title"], "New Expense")
            self.assertEqual(review["values"]["merchant"], "")
            self.assertEqual(len(review["line_items"]["rows"]), 1)

            long_notes = "Receipt #US-001\n" + ("Line detail note. " * 25)
            commit_file = td_path / "commit.json"
            commit_file.write_text(
                json.dumps(
                    {
                        "kind": "form",
                        "values": {
                            "merchant": "East Repair Inc.",
                            "amount": "154.06",
                            "date": "2019-11-02",
                            "category": "Other",
                            "notes": long_notes,
                        },
                        "line_items": [
                            {"id": "item-1", "cells": {"description": "Front and rear brake cables", "qty": "1", "unit_price": "100.00", "amount": "100.00"}},
                            {"id": "item-2", "cells": {"description": "New set of pedal arms", "qty": "2", "unit_price": "15.00", "amount": "30.00"}},
                            {"id": "item-3", "cells": {"description": "Labor 3hrs", "qty": "3", "unit_price": "5.00", "amount": "15.00"}},
                        ],
                        "meta": {"source": "receipt.png"},
                    }
                ),
                encoding="utf-8",
            )
            self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_ACCEPT_STAGE": "commit",
                    "BOLT_ACCEPT_COMMIT_JSON": str(commit_file),
                }
            )
            recent = self._run({"BOLT_APP_DATA_DIR": str(app_data)}, ["recent", "-"])
            self.assertEqual(len(recent), 1)
            self.assertIn("3 items", recent[0]["subtitle"])
            self.assertIn("Front and rear brake cables", recent[0]["body"])
            self.assertGreater(len(recent[0]["body"]), 350)


if __name__ == "__main__":
    unittest.main()
