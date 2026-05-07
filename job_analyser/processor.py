from __future__ import annotations

import logging

from job_analyser.ai.base import LLMProvider
from job_analyser.models import JobPosting
from job_analyser.sheets.client import SheetsClient

logger = logging.getLogger(__name__)


class Processor:
    def __init__(self, llm: LLMProvider, sheets: SheetsClient) -> None:
        self._llm = llm
        self._sheets = sheets

    def process_pending(self, postings: list[JobPosting]) -> int:
        all_skill_rows: list[list] = []
        processed_ids: list[str] = []

        for posting in postings:
            try:
                result = self._llm.extract_skills(posting.title, posting.description)
            except Exception as exc:
                logger.error("LLM extraction failed for %s: %s", posting.job_id, exc)
                self._sheets.update_cell_by_job_id(
                    "Postings", posting.job_id, "status", "failed"
                )
                continue

            rows = [
                [posting.job_id, skill, "hard", result.seniority_level]
                for skill in result.hard_skills
            ] + [
                [posting.job_id, skill, "soft", result.seniority_level]
                for skill in result.soft_skills
            ]
            all_skill_rows.extend(rows)
            processed_ids.append(posting.job_id)

        if all_skill_rows:
            self._sheets.append_rows("Skills_Breakdown", all_skill_rows)

        if processed_ids:
            self._sheets.batch_update_status("Postings", processed_ids, "status", "processed")

        return len(processed_ids)
