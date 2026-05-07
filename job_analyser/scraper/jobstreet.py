from __future__ import annotations

import time
from datetime import date

from job_analyser.scraper.base import BaseScraper
from job_analyser.models import JobPosting
from job_analyser.dedup import make_job_id

try:
    from scrapling.fetchers import DynamicFetcher
except ImportError:
    try:
        from scrapling import DynamicFetcher
    except ImportError:
        DynamicFetcher = None

_BASE_URL = "https://www.jobstreet.com.sg"
_SEARCH_URL = _BASE_URL + "/jobs/{keyword}"
_REQUEST_DELAY = 1.5


class JobStreetScraper(BaseScraper):
    def __init__(self, max_pages: int = 5) -> None:
        self._max_pages = max_pages
        self._fetcher = DynamicFetcher()

    def scrape(self, keyword: str) -> list[JobPosting]:
        postings: list[JobPosting] = []
        url = _SEARCH_URL.format(keyword=keyword.replace(" ", "-").lower())
        listing_page = self._fetcher.fetch(url, headless=True, network_idle=True)

        # CSS selectors are placeholders — update once selectors are confirmed
        cards = listing_page.css("[data-automation='job-card']")

        for card in cards:
            try:
                title = card.css_first("[data-automation='job-title']").text.strip()
                company = card.css_first("[data-automation='job-company-name']").text.strip()
                salary_el = card.css_first("[data-automation='job-salary']")
                salary_range = salary_el.text.strip() if salary_el else "N/A"
                link = card.css_first("a")
                source_url = _BASE_URL + link.attrib["href"] if link else ""

                time.sleep(_REQUEST_DELAY)
                detail = self._fetcher.fetch(source_url, headless=True, network_idle=True)
                desc_el = detail.css_first("[data-automation='jobDescription']")
                description = desc_el.text.strip() if desc_el else ""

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

        return postings
