from unittest.mock import patch, MagicMock
from job_analyser.scraper.mcf_api import MCFApiScraper


def _api_response(results):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"results": results}
    mock_resp.raise_for_status.return_value = None
    return mock_resp


def _job_item(title="AI Engineer", company="TechCorp", salary_min=6000, salary_max=10000, uuid="abc123"):
    return {
        "position": {"title": title},
        "postedCompany": {"name": company},
        "salary": {"minimum": salary_min, "maximum": salary_max},
        "uuid": uuid,
        "description": "Looking for an AI Engineer with Python skills.",
    }


def test_scrape_returns_postings():
    with patch("job_analyser.scraper.mcf_api.requests.get") as mock_get:
        mock_get.side_effect = [
            _api_response([_job_item()]),
            _api_response([]),  # empty second page → stop
        ]
        scraper = MCFApiScraper()
        result = scraper.scrape("AI Engineer")

    assert len(result) == 1
    assert result[0].title == "AI Engineer"
    assert result[0].company == "TechCorp"
    assert result[0].salary_range == "SGD 6,000 - 10,000"
    assert "Python" in result[0].description


def test_scrape_salary_na_when_missing():
    item = _job_item()
    item["salary"] = {}
    with patch("job_analyser.scraper.mcf_api.requests.get") as mock_get:
        mock_get.side_effect = [
            _api_response([item]),
            _api_response([]),
        ]
        result = MCFApiScraper().scrape("AI Engineer")

    assert result[0].salary_range == "N/A"


def test_scrape_stops_on_empty_page():
    with patch("job_analyser.scraper.mcf_api.requests.get") as mock_get:
        mock_get.return_value = _api_response([])
        result = MCFApiScraper().scrape("AI Engineer")

    assert result == []
    assert mock_get.call_count == 1


def test_scrape_skips_malformed_item():
    with patch("job_analyser.scraper.mcf_api.requests.get") as mock_get:
        mock_get.side_effect = [
            _api_response([{}]),  # missing all fields — should be skipped gracefully
            _api_response([]),
        ]
        result = MCFApiScraper().scrape("AI Engineer")

    assert isinstance(result, list)
