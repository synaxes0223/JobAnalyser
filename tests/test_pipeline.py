from datetime import date
from unittest.mock import MagicMock, patch
import pandas as pd
from job_analyser.pipeline import run_phase1, run_phase2
from job_analyser.config import Config
from job_analyser.models import JobPosting, WeightedSkill


def _config():
    return Config(
        llm_provider="anthropic",
        anthropic_api_key="test",
        openai_api_key="",
        groq_api_keys=[],
        apps_script_url="https://script.google.com/macros/s/test/exec",
    )


def _make_posting(job_id="abc", title="AI Engineer", company="Corp"):
    return JobPosting(
        job_id=job_id, source_url="", title=title, company=company,
        salary_range="N/A", description="desc", date_scraped=date.today(),
    )


def test_run_phase1_appends_new_jobs():
    mock_sheets = MagicMock()
    mock_sheets.read_sheet.side_effect = lambda name: (
        pd.DataFrame([{"keyword": "AI Engineer", "source_url": "", "ai_prompt_version": "v1", "status": "active", "source": "mycareersfuture"}])
        if name == "Config"
        else pd.DataFrame()
    )

    with patch("job_analyser.pipeline.create_scraper") as mock_factory:
        mock_factory.return_value.scrape.return_value = [_make_posting()]
        result = run_phase1(_config(), mock_sheets)

    assert result["jobs_found"] == 1
    # Verify append_rows was called for Postings
    calls = [c for c in mock_sheets.append_rows.call_args_list if c[0][0] == "Postings"]
    assert len(calls) == 1
    rows = calls[0][0][1]
    assert rows[0][0] == "abc"  # job_id


def test_run_phase1_skips_duplicates():
    mock_sheets = MagicMock()
    existing_id = _make_posting().job_id
    mock_sheets.read_sheet.side_effect = lambda name: (
        pd.DataFrame([{"keyword": "AI Engineer", "source_url": "", "ai_prompt_version": "v1", "status": "active", "source": "mycareersfuture"}])
        if name == "Config"
        else pd.DataFrame([{"job_id": existing_id}])
    )

    with patch("job_analyser.pipeline.create_scraper") as mock_factory:
        mock_factory.return_value.scrape.return_value = [_make_posting()]
        result = run_phase1(_config(), mock_sheets)

    assert result["jobs_found"] == 0


def test_run_phase1_logs_scraper_errors():
    mock_sheets = MagicMock()
    mock_sheets.read_sheet.side_effect = lambda name: (
        pd.DataFrame([{"keyword": "AI Engineer", "source_url": "", "ai_prompt_version": "v1", "status": "active", "source": "mycareersfuture"}])
        if name == "Config"
        else pd.DataFrame()
    )

    with patch("job_analyser.pipeline.create_scraper") as mock_factory:
        mock_factory.return_value.scrape.side_effect = Exception("blocked")
        result = run_phase1(_config(), mock_sheets)

    assert result["jobs_found"] == 0
    assert len(result["errors"]) == 1


def test_run_phase2_processes_pending_and_updates_trends():
    mock_sheets = MagicMock()
    mock_sheets.read_sheet.side_effect = lambda name: {
        "Postings": pd.DataFrame([{
            "job_id": "abc", "source_url": "", "title": "AI Engineer",
            "company": "Corp", "salary_range": "N/A", "description": "desc",
            "date_scraped": str(date.today()), "status": "pending",
        }]),
        "Skills_Breakdown": pd.DataFrame(),
    }.get(name, pd.DataFrame())
    mock_sheets.purge_old_rows.return_value = []

    with patch("job_analyser.pipeline.create_provider") as MockProvider:
        mock_llm = MagicMock()
        mock_llm.extract_skills.return_value = MagicMock(
            hard_skills=["Python"], soft_skills=[], seniority_level="Mid"
        )
        mock_llm.assign_market_weights.return_value = [
            WeightedSkill("Python", "hard", 1, "N/A", 8, 8.0)
        ]
        MockProvider.return_value = mock_llm
        result = run_phase2(_config(), mock_sheets)

    assert result["processed"] == 1
    assert result["trends_updated"] == False  # Skills_Breakdown is empty in mock


def test_run_phase2_trends_updated_true_when_skills_exist():
    mock_sheets = MagicMock()
    mock_sheets.read_sheet.side_effect = lambda name: {
        "Postings": pd.DataFrame([{
            "job_id": "abc", "source_url": "", "title": "AI Engineer",
            "company": "Corp", "salary_range": "N/A", "description": "desc",
            "date_scraped": str(date.today()), "status": "processed",
        }]),
        "Skills_Breakdown": pd.DataFrame([
            {"job_id": "abc", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Mid"},
        ]),
    }.get(name, pd.DataFrame())
    mock_sheets.purge_old_rows.return_value = []

    with patch("job_analyser.pipeline.create_provider") as MockProvider:
        mock_llm = MagicMock()
        mock_llm.assign_market_weights.return_value = [
            WeightedSkill("Python", "hard", 1, "N/A", 8, 8.0)
        ]
        MockProvider.return_value = mock_llm
        result = run_phase2(_config(), mock_sheets)

    assert result["processed"] == 0
    assert result["trends_updated"] == True
