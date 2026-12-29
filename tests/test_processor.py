import pytest
from unittest.mock import MagicMock
from datetime import date
from job_analyser.processor import Processor
from job_analyser.models import JobPosting, SkillsResult


def _make_posting(job_id="abc123", title="AI Engineer", description="Build AI"):
    return JobPosting(
        job_id=job_id,
        source_url="https://example.com",
        title=title,
        company="TechCorp",
        salary_range="N/A",
        description=description,
        date_scraped=date.today(),
    )


def test_process_job_writes_skills_to_sheet():
    mock_llm = MagicMock()
    mock_llm.extract_skills.return_value = SkillsResult(
        hard_skills=["Python", "PyTorch"],
        soft_skills=["Communication"],
        seniority_level="Senior",
    )
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)
    posting = _make_posting()

    processor.process_pending([posting])

    mock_sheets.append_rows.assert_called_once()
    rows = mock_sheets.append_rows.call_args[0][1]
    skill_names = [r[1] for r in rows]
    assert "Python" in skill_names
    assert "Communication" in skill_names


def test_process_job_marks_status_processed():
    mock_llm = MagicMock()
    mock_llm.extract_skills.return_value = SkillsResult(["Python"], [], "Mid")
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)
    posting = _make_posting()

    processor.process_pending([posting])

    mock_sheets.batch_update_status.assert_called_once_with(
        "Postings", ["abc123"], "status", "processed"
    )


def test_process_job_marks_failed_on_llm_error():
    mock_llm = MagicMock()
    mock_llm.extract_skills.side_effect = Exception("API error")
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)
    posting = _make_posting()

    count = processor.process_pending([posting])

    assert count == 0
    mock_sheets.update_cell_by_job_id.assert_called_with(
        "Postings", "abc123", "status", "failed"
    )


def test_process_pending_returns_processed_count():
    mock_llm = MagicMock()
    mock_llm.extract_skills.return_value = SkillsResult(["Python"], [], "Mid")
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)

    count = processor.process_pending([_make_posting("id1"), _make_posting("id2")])

    assert count == 2


def test_process_flushes_on_keyboard_interrupt():
    # id1 succeeds, id2 raises KeyboardInterrupt — id1's data must still be saved
    call_count = 0

    def _extract(title, desc):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise KeyboardInterrupt
        return SkillsResult(["Python"], [], "Mid")

    mock_llm = MagicMock()
    mock_llm.extract_skills.side_effect = _extract
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)

    with pytest.raises(KeyboardInterrupt):
        processor.process_pending([_make_posting("id1"), _make_posting("id2")])

    mock_sheets.batch_update_status.assert_called_once_with(
        "Postings", ["id1"], "status", "processed"
    )
