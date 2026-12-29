from __future__ import annotations

import re
from datetime import date

import requests

from job_analyser.scraper.base import BaseScraper
from job_analyser.models import JobPosting
from job_analyser.dedup import make_job_id


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    return re.sub(r"\s+", " ", text).strip()

_API_URL = "https://api.mycareersfuture.gov.sg/v2/jobs"
_PAGE_SIZE = 100


class MCFApiScraper(BaseScraper):
    def __init__(self, max_results: int = 500) -> None:
        self._max_results = max_results

    def scrape(self, keyword: str) -> list[JobPosting]:
        postings: list[JobPosting] = []
        limit = min(_PAGE_SIZE, self._max_results)
        skip = 0

        while len(postings) < self._max_results:
            params = {
                "search": keyword,
                "limit": limit,
                "skip": skip,
                "sortBy": "new_posting_date",
            }
            resp = requests.get(_API_URL, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()

            results = data.get("results", [])
            if not results:
                break

            for item in results:
                try:
                    title = item.get("title", "")
                    company = (item.get("postedCompany") or {}).get("name", "")
                    salary = item.get("salary") or {}
                    salary_min = salary.get("minimum")
                    salary_max = salary.get("maximum")
                    if salary_min and salary_max:
                        salary_range = f"SGD {salary_min:,} - {salary_max:,}"
                    elif salary_min:
                        salary_range = f"SGD {salary_min:,}"
                    else:
                        salary_range = "N/A"

                    uuid = item.get("uuid", "")
                    source_url = f"https://www.mycareersfuture.gov.sg/job/{uuid}" if uuid else ""
                    description = _strip_html(item.get("description", ""))

                    postings.append(
                        JobPosting(
                            job_id=make_job_id(title, company),
                            source_url=source_url,
                            title=title,
                            company=company,
                            salary_range=salary_range,
                            description=description,
                            date_scraped=date.today(),
                        )
                    )
                except Exception:
                    continue

            if len(results) < limit:
                break
            skip += limit

        return postings
