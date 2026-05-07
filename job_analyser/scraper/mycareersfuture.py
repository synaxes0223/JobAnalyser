import time
from datetime import date

from job_analyser.scraper.base import BaseScraper
from job_analyser.models import JobPosting
from job_analyser.dedup import make_job_id


# Module-level name so tests can patch 'job_analyser.scraper.mycareersfuture.DynamicFetcher'
try:
    from scrapling.fetchers import DynamicFetcher
except ImportError:
    try:
        from scrapling import DynamicFetcher  # fallback for older versions
    except ImportError:
        DynamicFetcher = None  # will be replaced by mock in tests

_BASE_URL = "https://www.mycareersfuture.gov.sg"
_SEARCH_URL = _BASE_URL + "/search?search={keyword}&sortBy=new_posting_date"
_REQUEST_DELAY = 1.5  # seconds between detail page fetches


class MCFScrapingScraper(BaseScraper):
    def __init__(self, max_pages: int = 5) -> None:
        self._max_pages = max_pages
        self._fetcher = DynamicFetcher()

    def scrape(self, keyword: str) -> list[JobPosting]:
        postings: list[JobPosting] = []
        url = _SEARCH_URL.format(keyword=keyword.replace(" ", "+"))
        listing_page = self._fetcher.fetch(url, headless=True, network_idle=True)
        cards = listing_page.css("[data-testid='job-card']")

        for card in cards:
            try:
                title = card.css_first("[data-testid='job-title']").text.strip()
                company = card.css_first("[data-testid='company-name']").text.strip()
                salary_el = card.css_first("[data-testid='salary']")
                salary_range = salary_el.text.strip() if salary_el else "N/A"
                link = card.css_first("a")
                source_url = _BASE_URL + link.attrib["href"] if link else ""

                time.sleep(_REQUEST_DELAY)
                detail = self._fetcher.fetch(source_url, headless=True, network_idle=True)
                desc_el = detail.css_first("[data-testid='job-description']")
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
