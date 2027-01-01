from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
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
        receipt_date = date.today().replace(day=8).isoformat()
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
                                "extracted_text": f"BLUE BOTTLE COFFEE\n{receipt_date}\nLatte 6.50\nTOTAL $6.50\n",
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
                            "date": receipt_date,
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
        today = date.today()
        day_one = today.replace(day=1).isoformat()
        day_two = today.replace(day=2).isoformat()
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            csv_file = td_path / "bank.csv"
            csv_file.write_text(
                f"Date,Merchant,Amount\n{day_one},Trader Joe's,48.20\n{day_two},Uber Trip,19.80\n",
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

    def test_universal_receipt_layouts_acme_thermal_and_ai_fences(self) -> None:
        acme_ocr = (
            "Acme Inc.\nACME\n1 Glenwood Dr.\nNew York, NY 10034\n"
            "BILL TO\nJohn Smith\n8708 South Catherine Street\nBrooklyn, NY 11218\n"
            "SHIP TO\n8831 South Gates Drive\nHuntington, NY 11743\n"
            "RECEIPT #\nUS-011\nRECEIPT DATE\n27/04/2026\nP.O. #\n10/02/2026\n"
            "RECEIPT TOTAL\n$200\n"
            "QTY\nDESCRIPTION\nUNIT PRICE\nAMOUNT\n"
            "1\nFishing Rod\n50.00\n50.00\n"
            "2\nThe Boy the Mole the Fox and the\nHorse\n50.00\n50.00\n"
            "3\n100.00\n100.00\nDesk table with drawer\n"
            "TOTAL\n200.00\n"
        )
        thermal_ocr = (
            "Blue Oak Roasters Cafe\n742 Evergreen Terrace\nApr 27, 2026\n"
            "Oat Milk Latte\n$5.25\n"
            "Almond Croissant\n$4.50\n"
            "Subtotal\n$9.75\nTax\n$0.80\nTotal $10.55\n"
        )
        tabular_qty_first = (
            "Hardware Depot Co.\nInvoice #HD-99\n2026-05-03\n"
            "QTY DESCRIPTION UNIT PRICE AMOUNT\n"
            "2 Brass Nozzle $12.50 $25.00\n"
            "1x Garden Hose $30.00\n"
            "TOTAL $55.00\n"
        )
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            cases = [
                ("acme.png", acme_ocr, "Acme Inc.", "200.00", "2026-04-27", 3, "The Boy the Mole the Fox and the Horse"),
                ("cafe.png", thermal_ocr, "Blue Oak Roasters Cafe", "10.55", "2026-04-27", 2, "Oat Milk Latte"),
                ("hd.png", tabular_qty_first, "Hardware Depot Co.", "55.00", "2026-05-03", 2, "Brass Nozzle"),
            ]
            for name, text, exp_m, exp_a, exp_d, exp_cnt, exp_item in cases:
                intake = td_path / f"{name}.json"
                intake.write_text(
                    json.dumps(
                        {
                            "stage": "ingest",
                            "files": [
                                {
                                    "name": name,
                                    "path": str(td_path / name),
                                    "mime": "image/png",
                                    "size_bytes": 100,
                                    "extracted_text": text,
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
                rev = out["review"]
                self.assertEqual(rev["values"]["merchant"], exp_m, name)
                self.assertEqual(rev["values"]["amount"], exp_a, name)
                self.assertEqual(rev["values"]["date"], exp_d, name)
                rows = rev["line_items"]["rows"]
                self.assertEqual(len(rows), exp_cnt, f"{name}: {rows}")
                self.assertTrue(any(exp_item in r["cells"]["description"] for r in rows), f"{name}: {rows}")

            # Verify read_only empty row and BOLT_APP_SETTINGS_JSON fallback.
            empty_overview = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(app_data),
                    "BOLT_APP_SETTINGS_JSON": json.dumps({"currency": "EUR", "monthly_budget": "3500", "default_category": "Meals"}),
                },
                ["overview", "-"],
            )
            self.assertEqual(empty_overview[0]["read_only"], True)
            self.assertEqual(empty_overview[0]["kpi_unit"], "EUR")
            self.assertEqual(empty_overview[0]["kpi_max"], 3500.0)

    def test_acme_receipt_visual_rows_and_raw_columnar_ocr(self) -> None:
        acme_visual_rows = (
            "Acme Inc.  АСМЕ\n"
            "1 Glenwood Dr.\n"
            "New York, NY 10034\n"
            "BILL TO  SHIP TO  RECEIPT #  US-011\n"
            "John Smith  8831 South Gates Drive  RECEIPT DATE 27/04/2026\n"
            "8708 South Catherine Street Huntington, NY 11743  P.O. #  10/02/2026\n"
            "Brooklyn, NY 11218\n"
            "RECEIPT TOTAL  $200\n"
            "QTY  DESCRIPTION  UNIT PRICE  AMOUNT\n"
            "Fishing Rod  50.00  50.00\n"
            "2  TorsBoy the Mole the Fox and the  50.00  50.00\n"
            "100.00  100.00\n"
            "Desk table with drawer\n"
            "TOTAL  200.00\n"
        )
        acme_raw_columnar = (
            "Acme Inc.\n1 Glenwood Dr.\nNew York, NY 10034\n"
            "BILL TO\nJohn Smith\n8708 South Catherine Street\nBrooklyn, NY 11218\n"
            "SHIP TO\n8831 South Gates Drive\nHuntington, NY 11743\n"
            "RECEIPT TOTAL\nQTY\n2\nDESCRIPTION\nFishing Rod\n"
            "TorsBoy the Mole the Fox and the\nDesk table with drawer\nАСМЕ\n"
            "RECEIPT #\nRECEIPT DATE\nP.O. #\nUS-011\n27/04/2026\n10/02/2026\n$200\n"
            "UNIT PRICE\n50.00\n50.00\n100.00\nTOTAL\nAMOUNT\n50.00\n50.00\n100.00\n200.00\n"
        )
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            app_data = td_path / "app_data"
            for idx, ocr_text in enumerate((acme_visual_rows, acme_raw_columnar)):
                intake = td_path / f"acme-{idx}.json"
                intake.write_text(
                    json.dumps(
                        {
                            "stage": "ingest",
                            "files": [
                                {
                                    "name": f"acme-{idx}.png",
                                    "path": str(td_path / f"acme-{idx}.png"),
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
                rev = out["review"]
                self.assertEqual(rev["kind"], "form")
                self.assertEqual(rev["values"]["merchant"], "Acme Inc.")
                self.assertEqual(rev["values"]["amount"], "200.00")
                self.assertEqual(rev["values"]["date"], "2026-04-27")
                self.assertIn("US-011", rev["values"]["notes"])
                self.assertIn("10/02/2026", rev["values"]["notes"])
                self.assertNotIn("#RECEIPT", rev["values"]["notes"])

                rows = rev["line_items"]["rows"]
                self.assertEqual(len(rows), 3, f"case {idx}: {rows}")
                descs = [r["cells"]["description"] for r in rows]
                self.assertEqual(descs[0], "Fishing Rod")
                self.assertIn("TorsBoy the Mole the Fox and the", descs[1])
                self.assertEqual(descs[2], "Desk table with drawer")
                self.assertFalse(any("acme" in d.lower() or "асме" in d.lower() for d in descs), descs)
                total_sum = sum(float(r["cells"]["amount"]) for r in rows)
                self.assertAlmostEqual(total_sum, 200.0, places=2)

    def test_east_repair_visual_row_ocr(self) -> None:
        east_visual = (
            "SALES RECEIPT\n"
            "SOLD TO  SHIP TO  RECEIPT #  US-001\n"
            "John Smith  John Smith  RECEIPT DATE  11/02/2019\n"
            "2 Court Square  3787 Pineview Drive\n"
            "New York, NY 12210  Cambridge, MA 12210  P.O.#  2312/2019\n"
            "DUE DATE  26/02/2019\n"
            "East Repair Inc.\n"
            "1912 Harvest Lane\n"
            "New York, NY 12210\n"
            "DESCRIPTION  UNIT PRICE  QTY  AMOUNT\n"
            "Front and rear brake cables  100.00  100.00\n"
            "New set of pedal arms  15.00  2  30.00\n"
            "Labor 3hrs  5.00 3  15.00\n"
            "SUBTOTAL  145.00\n"
            "Sales Tax 6.25%  9.06\n"
            "SALES RECEIPT TOTAL\n"
            "$154.06\n"
        )
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            intake = td_path / "east-vis.json"
            intake.write_text(
                json.dumps(
                    {
                        "stage": "ingest",
                        "files": [
                            {
                                "name": "east.png",
                                "path": str(td_path / "east.png"),
                                "mime": "image/png",
                                "size_bytes": 100,
                                "extracted_text": east_visual,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(td_path / "app_data"),
                    "BOLT_ACCEPT_STAGE": "ingest",
                    "BOLT_ACCEPT_FILES_JSON": str(intake),
                }
            )
            rev = out["review"]
            self.assertEqual(rev["values"]["merchant"], "East Repair Inc.")
            self.assertEqual(rev["values"]["amount"], "154.06")
            self.assertEqual(rev["values"]["date"], "2019-11-02")
            self.assertIn("US-001", rev["values"]["notes"])
            self.assertIn("2312/2019", rev["values"]["notes"])
            rows = rev["line_items"]["rows"]
            self.assertEqual(len(rows), 3, rows)
            self.assertEqual(rows[0]["cells"]["description"], "Front and rear brake cables")
            self.assertEqual(rows[0]["cells"]["amount"], "100.00")
            self.assertEqual(rows[1]["cells"]["amount"], "30.00")
            self.assertEqual(rows[2]["cells"]["amount"], "15.00")

    def test_joes_diner_receipt_notes_tax_and_trimmed_item_desc(self) -> None:
        joes_ocr = (
            "Joe's Diner\n"
            "Ocean City, NJ\n"
            "Phone: (609) 555-5678\n"
            "Date: April 5, 2024  1:26 PM\n"
            "1x Burger  $10.00\n"
            "1 x Salad  $8.00\n"
            "2 x Soft Drink  $10.00\n"
            "1 x Pie - $7.00  $10.00\n"
            "Tax  $4.50\n"
            "$45.00\n"
            "Thank you for visiting!\n"
        )
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            intake = td_path / "joes.json"
            intake.write_text(
                json.dumps(
                    {
                        "stage": "ingest",
                        "files": [
                            {
                                "name": "joes.png",
                                "path": str(td_path / "joes.png"),
                                "mime": "image/png",
                                "size_bytes": 100,
                                "extracted_text": joes_ocr,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out = self._run(
                {
                    "BOLT_APP_DATA_DIR": str(td_path / "app_data"),
                    "BOLT_ACCEPT_STAGE": "ingest",
                    "BOLT_ACCEPT_FILES_JSON": str(intake),
                }
            )
            rev = out["review"]
            self.assertEqual(rev["values"]["merchant"], "Joe's Diner")
            self.assertEqual(rev["values"]["amount"], "45.00")
            self.assertEqual(rev["values"]["date"], "2024-04-05")
            self.assertEqual(rev["values"]["category"], "Meals")
            self.assertIn("Tax $4.50", rev["values"]["notes"])
            rows = rev["line_items"]["rows"]
            self.assertEqual([r["cells"]["description"] for r in rows], ["Burger", "Salad", "Soft Drink", "Pie"])


if __name__ == "__main__":
    unittest.main()
