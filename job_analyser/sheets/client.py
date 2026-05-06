from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class SheetsClient:
    def __init__(self, credentials_path: str, spreadsheet_id: str) -> None:
        creds = Credentials.from_service_account_file(credentials_path, scopes=SCOPES)
        gc = gspread.authorize(creds)
        self._spreadsheet = gc.open_by_key(spreadsheet_id)

    def read_sheet(self, name: str) -> pd.DataFrame:
        ws = self._spreadsheet.worksheet(name)
        records = ws.get_all_records()
        return pd.DataFrame(records)

    def append_rows(self, name: str, rows: list[list[Any]]) -> None:
        ws = self._spreadsheet.worksheet(name)
        ws.append_rows(rows, value_input_option="USER_ENTERED")

    def overwrite_sheet(self, name: str, headers: list[str], rows: list[list[Any]]) -> None:
        ws = self._spreadsheet.worksheet(name)
        ws.clear()
        ws.append_row(headers)
        if rows:
            ws.append_rows(rows, value_input_option="USER_ENTERED")

    def update_cell_by_job_id(
        self, sheet_name: str, job_id: str, col_name: str, value: str
    ) -> None:
        ws = self._spreadsheet.worksheet(sheet_name)
        df = pd.DataFrame(ws.get_all_records())
        if df.empty or "job_id" not in df.columns:
            return
        matches = df.index[df["job_id"] == job_id].tolist()
        if not matches:
            return
        col_idx = df.columns.tolist().index(col_name) + 1  # 1-indexed
        ws.update_cell(matches[0] + 2, col_idx, value)  # +2: 1-indexed + header

    def purge_old_rows(
        self, sheet_name: str, date_col: str, cutoff_days: int = 180
    ) -> list[str]:
        """Delete rows older than cutoff_days. Returns list of deleted job_ids."""
        ws = self._spreadsheet.worksheet(sheet_name)
        df = pd.DataFrame(ws.get_all_records())
        if df.empty or date_col not in df.columns:
            return []
        cutoff = date.today() - timedelta(days=cutoff_days)
        df[date_col] = pd.to_datetime(df[date_col]).dt.date
        old_mask = df[date_col] < cutoff
        purged_ids = (
            df[old_mask]["job_id"].tolist() if "job_id" in df.columns else []
        )
        for idx in reversed(df[old_mask].index.tolist()):
            ws.delete_rows(idx + 2)
        return purged_ids

    def delete_rows_by_job_ids(self, sheet_name: str, job_ids: list[str]) -> int:
        """Delete all rows in sheet_name where job_id is in job_ids."""
        if not job_ids:
            return 0
        ws = self._spreadsheet.worksheet(sheet_name)
        df = pd.DataFrame(ws.get_all_records())
        if df.empty or "job_id" not in df.columns:
            return 0
        to_delete = df[df["job_id"].isin(job_ids)].index.tolist()
        for idx in reversed(to_delete):
            ws.delete_rows(idx + 2)
        return len(to_delete)
