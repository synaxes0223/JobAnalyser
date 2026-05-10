from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd

from job_analyser.ai.factory import create_provider
from job_analyser.config import Config, load_config
from job_analyser.models import JobPosting


def _parse_date(s: str) -> date:
    s = s.strip()
    try:
        return date.fromisoformat(s)
    except ValueError:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
from job_analyser.processor import Processor
from job_analyser.aggregator import aggregate_skills, build_market_trends
from job_analyser.scraper.factory import create_scraper
from job_analyser.sheets.client import SheetsClient
from job_analyser.sheets.schema import MARKET_TRENDS_COLS

logger = logging.getLogger(__name__)


def run_phase1(config: Config, sheets: SheetsClient) -> dict:
    config_df = sheets.read_sheet("Config")
    active = config_df[config_df["status"].str.lower() == "active"]
    existing_postings = sheets.read_sheet("Postings")
    jobs_found = 0
    errors: list[str] = []

    for _, row in active.iterrows():
        keyword = row["keyword"]
        source = str(row.get("source", "mycareersfuture")).strip() or "mycareersfuture"
        try:
            scraper = create_scraper(source)
            postings = scraper.scrape(keyword)
        except Exception as exc:
            msg = f"Scrape failed for keyword '{keyword}': {exc}"
            logger.error(msg)
            errors.append(msg)
            continue

        new_rows = []
        existing_ids = set(existing_postings["job_id"].values) if not existing_postings.empty and "job_id" in existing_postings.columns else set()
        for p in postings:
            if p.job_id not in existing_ids:
                new_rows.append([
                    p.job_id, p.source_url, p.title, p.company,
                    p.salary_range, p.description, str(p.date_scraped), p.status,
                ])
        if new_rows:
            sheets.append_rows("Postings", new_rows)
            jobs_found += len(new_rows)

    sheets.append_rows("Logs", [[
        datetime.now().isoformat(), "phase1", "completed",
        jobs_found, 0, "; ".join(errors) or "none",
    ]])
    return {"jobs_found": jobs_found, "errors": errors}


def run_phase2(config: Config, sheets: SheetsClient) -> dict:
    llm = create_provider(config)
    processor = Processor(llm, sheets)

    postings_df = sheets.read_sheet("Postings")
    pending_df = postings_df[postings_df["status"] == "pending"]

    pending_postings = [
        JobPosting(
            job_id=str(row["job_id"]),
            source_url=str(row["source_url"]),
            title=str(row["title"]),
            company=str(row["company"]),
            salary_range=str(row["salary_range"]),
            description=str(row["description"]),
            date_scraped=_parse_date(str(row["date_scraped"])),
            status=str(row["status"]),
        )
        for _, row in pending_df.iterrows()
    ]

    try:
        processed = processor.process_pending(pending_postings)
    except KeyboardInterrupt:
        logger.info("Processing interrupted by user. Aggregation skipped.")
        sheets.append_rows("Logs", [[
            datetime.now().isoformat(), "phase2", "interrupted",
            0, 0, "interrupted by user — partial progress saved",
        ]])
        raise

    skills_df = sheets.read_sheet("Skills_Breakdown")
    all_postings_df = sheets.read_sheet("Postings")
    aggregated = aggregate_skills(skills_df, all_postings_df)

    if aggregated:
        weighted = build_market_trends(aggregated, llm)
        rows = sorted(
            [
                [w.skill_name, w.skill_type, w.frequency, w.avg_salary,
                 w.market_weight, w.priority_score]
                for w in weighted
            ],
            key=lambda r: r[5],  # priority_score descending
            reverse=True,
        )
        sheets.overwrite_sheet("Market_Trends", MARKET_TRENDS_COLS, rows)

    purged_ids = sheets.purge_old_rows("Postings", "date_scraped")
    sheets.delete_rows_by_job_ids("Skills_Breakdown", purged_ids)

    sheets.append_rows("Logs", [[
        datetime.now().isoformat(), "phase2", "completed",
        0, processed, f"purged {len(purged_ids)} old jobs",
    ]])
    return {"processed": processed, "trends_updated": bool(aggregated)}


def run_full(config: Config | None = None) -> None:
    if config is None:
        config = load_config()
    sheets = SheetsClient(config.apps_script_url)
    run_phase1(config, sheets)
    run_phase2(config, sheets)
