from unittest.mock import MagicMock, patch
from job_analyser.scraper.mycareersfuture import MCFScrapingScraper as MCFScraper


def _make_card(title="AI Engineer", company="TechCorp Pte. Ltd.",
               salary="SGD 6,000 - 10,000", href="/job/12345"):
    card = MagicMock()

    def css_first(sel):
        mapping = {
            "[data-testid='job-title']": MagicMock(text=title),
            "[data-testid='company-name']": MagicMock(text=company),
            "[data-testid='salary']": MagicMock(text=salary) if salary else None,
            "a": MagicMock(attrib={"href": href}),
        }
        return mapping.get(sel)

    card.css_first.side_effect = css_first
    return card


def _make_detail_page(description="We are looking for an AI Engineer with Python skills."):
    page = MagicMock()
    page.css_first.return_value = MagicMock(text=description)
    return page


def test_scrape_returns_job_postings():
    listing_page = MagicMock()
    listing_page.css.return_value = [_make_card()]
    detail_page = _make_detail_page()

    with patch("job_analyser.scraper.mycareersfuture.DynamicFetcher") as MockFetcher:
        instance = MockFetcher.return_value
        instance.fetch.side_effect = [listing_page, detail_page]
        scraper = MCFScraper()
        result = scraper.scrape("AI Engineer")

    assert len(result) == 1
    assert result[0].title == "AI Engineer"
    assert result[0].company == "TechCorp Pte. Ltd."
    assert result[0].salary_range == "SGD 6,000 - 10,000"
    assert "Python" in result[0].description


def test_scrape_uses_na_when_salary_missing():
    listing_page = MagicMock()
    listing_page.css.return_value = [_make_card(salary=None)]
    detail_page = _make_detail_page()

    with patch("job_analyser.scraper.mycareersfuture.DynamicFetcher") as MockFetcher:
        instance = MockFetcher.return_value
        instance.fetch.side_effect = [listing_page, detail_page]
        scraper = MCFScraper()
        result = scraper.scrape("AI Engineer")

    assert result[0].salary_range == "N/A"


def test_scrape_skips_card_with_missing_title():
    bad_card = MagicMock()
    bad_card.css_first.side_effect = Exception("element not found")
    listing_page = MagicMock()
    listing_page.css.return_value = [bad_card]

    with patch("job_analyser.scraper.mycareersfuture.DynamicFetcher") as MockFetcher:
        instance = MockFetcher.return_value
        instance.fetch.return_value = listing_page
        scraper = MCFScraper()
        result = scraper.scrape("AI Engineer")

    assert result == []
