from __future__ import annotations

from typing import Any

import pandas as pd
import requests


class SheetsClient:
    def __init__(self, web_app_url: str) -> None:
        self._url = web_app_url

    def _post(self, payload: dict) -> Any:
        resp = requests.post(self._url, json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def read_sheet(self, name: str) -> pd.DataFrame:
        records = self._post({"action": "read_sheet", "sheet": name})
        return pd.DataFrame(records)

    def append_rows(self, name: str, rows: list[list[Any]]) -> None:
        self._post({"action": "append_rows", "sheet": name, "rows": rows})

    def overwrite_sheet(self, name: str, headers: list[str], rows: list[list[Any]]) -> None:
        self._post({"action": "overwrite_sheet", "sheet": name, "headers": headers, "rows": rows})

    def update_cell_by_job_id(
        self, sheet_name: str, job_id: str, col_name: str, value: str
    ) -> None:
        self._post({
            "action": "update_cell_by_job_id",
            "sheet": sheet_name,
            "job_id": job_id,
            "col": col_name,
            "value": value,
        })

    def purge_old_rows(
        self, sheet_name: str, date_col: str, cutoff_days: int = 180
    ) -> list[str]:
        result = self._post({
            "action": "purge_old_rows",
            "sheet": sheet_name,
            "date_col": date_col,
            "cutoff_days": cutoff_days,
        })
        return result.get("purgedIds", [])

    def delete_rows_by_job_ids(self, sheet_name: str, job_ids: list[str]) -> int:
        result = self._post({
            "action": "delete_rows_by_job_ids",
            "sheet": sheet_name,
            "job_ids": job_ids,
        })
        return result.get("deleted", 0)
