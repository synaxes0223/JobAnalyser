from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pandas as pd

from job_analyser.dedup import make_job_id
from job_analyser.models import JobPosting

logger = logging.getLogger(__name__)


def import_from_file(path: str) -> list[JobPosting]:
    p = Path(path)
    if p.suffix == ".csv":
        df = pd.read_csv(path)
    elif p.suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    else:
        raise ValueError(f"Unsupported file type: {p.suffix}. Use .csv or .xlsx")

    postings: list[JobPosting] = []
    for idx, row in df.iterrows():
        title = str(row.get("title", "")).strip()
        company = str(row.get("company", "")).strip()
        # Handle NaN values from pandas
        if title == "nan" or title == "":
            logger.warning("Skipping row %s: missing title", idx)
            continue
        if company == "nan" or company == "":
            logger.warning("Skipping row %s: missing company", idx)
            continue
        postings.append(
            JobPosting(
                job_id=make_job_id(title, company),
                source_url=str(row.get("source_url", "")),
                title=title,
                company=company,
                salary_range=str(row.get("salary_range", "N/A")),
                description=str(row.get("description", "")),
                date_scraped=date.today(),
            )
        )
    return postings
