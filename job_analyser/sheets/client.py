from __future__ import annotations

import logging
import time
from typing import Any

import pandas as pd
import requests

logger = logging.getLogger(__name__)


class SheetsClient:
    def __init__(self, web_app_url: str) -> None:
        self._url = web_app_url

    def _post(self, payload: dict, *, retries: int = 3) -> Any:
        delay = 5
        for attempt in range(retries):
            try:
                resp = requests.post(self._url, json=payload, timeout=60)
                resp.raise_for_status()
                return resp.json()
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                if attempt == retries - 1:
                    raise
                logger.warning("Apps Script request timed out (attempt %d/%d), retrying in %ds…",
                               attempt + 1, retries, delay)
                time.sleep(delay)
                delay *= 2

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

    def batch_update_status(
        self, sheet_name: str, job_ids: list[str], col_name: str, value: str
    ) -> int:
        result = self._post({
            "action": "batch_update_status",
            "sheet": sheet_name,
            "job_ids": job_ids,
            "col": col_name,
            "value": value,
        })
        return result.get("updated", 0)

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
