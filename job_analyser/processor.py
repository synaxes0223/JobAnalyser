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

    def process_pending(self, postings: list[JobPosting], checkpoint_every: int = 50) -> int:
        all_skill_rows: list[list] = []
        processed_ids: list[str] = []
        total_processed = 0

        def _flush() -> None:
            nonlocal total_processed
            if all_skill_rows:
                self._sheets.append_rows("Skills_Breakdown", list(all_skill_rows))
                all_skill_rows.clear()
            if processed_ids:
                self._sheets.batch_update_status("Postings", list(processed_ids), "status", "processed")
                total_processed += len(processed_ids)
                logger.info("Checkpoint: %d jobs saved to Sheets (total so far: %d)",
                            len(processed_ids), total_processed)
                processed_ids.clear()

        try:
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

                if len(processed_ids) >= checkpoint_every:
                    _flush()
        except KeyboardInterrupt:
            logger.info(
                "Interrupted — saving %d pending records before exit...", len(processed_ids)
            )
            raise
        finally:
            _flush()

        return total_processed
