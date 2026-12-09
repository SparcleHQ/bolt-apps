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


if __name__ == "__main__":
    unittest.main()
