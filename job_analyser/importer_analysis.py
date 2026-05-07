from __future__ import annotations

import json
import re
from pathlib import Path

from job_analyser.sheets.client import SheetsClient
from job_analyser.sheets.schema import MARKET_TRENDS_COLS

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]+?)\s*```", re.IGNORECASE)
_JSON_ARRAY_RE = re.compile(r"(\[[\s\S]+\])", re.IGNORECASE)


def _unescape_markdown(text: str) -> str:
    """Remove markdown/HTML escape artifacts produced by chat-UI copy-paste."""
    text = text.replace("&#x20;", " ")   # HTML space entity
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    # Unescape markdown backslash-escaped punctuation: \[ \] \{ \} \_ \* etc.
    text = re.sub(r"\\([\[\]{}_*`#|>!~])", r"\1", text)
    return text


def _extract_json(text: str) -> list:
    text = _unescape_markdown(text)
    # Try fenced code block first (```json ... ``` or ``` ... ```)
    match = _JSON_BLOCK_RE.search(text)
    if match:
        return json.loads(match.group(1))
    # Fall back: find a bare JSON array anywhere in the text
    match = _JSON_ARRAY_RE.search(text)
    if match:
        return json.loads(match.group(1))
    raise ValueError("No JSON code block found in file")


def _is_skills(items: list) -> bool:
    return bool(items) and "job_id" in items[0]


def _is_weights(items: list) -> bool:
    return bool(items) and "skill_name" in items[0] and "market_weight" in items[0]


def import_analysis_file(file_path: str, sheets: SheetsClient) -> dict:
    text = Path(file_path).read_text(encoding="utf-8")
    items = _extract_json(text)

    if not items:
        return {"type": "empty", "postings_marked": 0, "rows_written": 0}

    if _is_skills(items):
        return _import_skills(items, sheets)
    elif _is_weights(items):
        return _import_weights(items, sheets)
    else:
        keys = list(items[0].keys())
        raise ValueError(f"Unrecognised JSON schema — found keys: {keys}")


def _import_skills(items: list, sheets: SheetsClient) -> dict:
    postings_marked = 0
    rows_written = 0

    for entry in items:
        job_id = entry.get("job_id", "")
        hard_skills = entry.get("hard_skills", [])
        soft_skills = entry.get("soft_skills", [])
        seniority = entry.get("seniority_level", "")

        rows = [
            [job_id, skill, "hard", seniority] for skill in hard_skills
        ] + [
            [job_id, skill, "soft", seniority] for skill in soft_skills
        ]

        if rows:
            sheets.append_rows("Skills_Breakdown", rows)
            rows_written += len(rows)

        sheets.update_cell_by_job_id("Postings", job_id, "status", "processed")
        postings_marked += 1

    return {"type": "skills", "postings_marked": postings_marked, "rows_written": rows_written}


def _import_weights(items: list, sheets: SheetsClient) -> dict:
    sorted_items = sorted(items, key=lambda w: w["priority_score"], reverse=True)
    rows = [
        [
            w["skill_name"], w["skill_type"],
            w.get("frequency", ""), w.get("avg_salary", "N/A"),
            w["market_weight"], w["priority_score"],
        ]
        for w in sorted_items
    ]
    sheets.overwrite_sheet("Market_Trends", MARKET_TRENDS_COLS, rows)
    return {"type": "weights", "rows_written": len(rows)}
