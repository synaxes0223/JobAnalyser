from abc import ABC, abstractmethod
from job_analyser.models import JobPosting


class BaseScraper(ABC):
    @abstractmethod
    def scrape(self, keyword: str) -> list[JobPosting]:
        ...
