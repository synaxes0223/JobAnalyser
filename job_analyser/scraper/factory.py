from __future__ import annotations

from job_analyser.scraper.base import BaseScraper


def create_scraper(source: str) -> BaseScraper:
    source = source.strip().lower()
    if source == "mycareersfuture":
        from job_analyser.scraper.mcf_api import MCFApiScraper
        return MCFApiScraper()
    if source == "mycareersfuture_scraping":
        from job_analyser.scraper.mycareersfuture import MCFScrapingScraper
        return MCFScrapingScraper()
    if source == "jobstreet":
        from job_analyser.scraper.jobstreet import JobStreetScraper
        return JobStreetScraper()
    raise ValueError(f"Unknown scraper source: '{source}'")
