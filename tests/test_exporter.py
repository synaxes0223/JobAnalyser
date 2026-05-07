import os
import pytest
from unittest.mock import MagicMock
import pandas as pd
from job_analyser.exporter import export_skills_prompts

def _mock_sheets(pending_count=12):
    rows = [
        {
            "job_id": f"id{i}", "title": f"Job {i}", "company": "Corp",
            "description": f"Description for job {i}.", "status": "pending",
        }
        for i in range(pending_count)
    ]
    mock = MagicMock()
    mock.read_sheet.return_value = pd.DataFrame(rows)
    return mock

def test_export_creates_chunked_files(tmp_path):
    sheets = _mock_sheets(pending_count=12)
    files = export_skills_prompts(sheets, output_dir=tmp_path, chunk_size=10)
    assert len(files) == 2  # 12 jobs → 2 files

def test_export_file_contains_job_id(tmp_path):
    sheets = _mock_sheets(pending_count=1)
    files = export_skills_prompts(sheets, output_dir=tmp_path, chunk_size=10)
    content = files[0].read_text(encoding="utf-8")
    assert "id0" in content

def test_export_file_contains_schema(tmp_path):
    sheets = _mock_sheets(pending_count=1)
    files = export_skills_prompts(sheets, output_dir=tmp_path, chunk_size=10)
    content = files[0].read_text(encoding="utf-8")
    assert "hard_skills" in content
    assert "seniority_level" in content

def test_export_returns_empty_when_no_pending(tmp_path):
    mock = MagicMock()
    mock.read_sheet.return_value = pd.DataFrame(
        [{"job_id": "x", "title": "T", "company": "C",
          "description": "D", "status": "processed"}]
    )
    files = export_skills_prompts(mock, output_dir=tmp_path, chunk_size=10)
    assert files == []

def test_chunk_boundary(tmp_path):
    sheets = _mock_sheets(pending_count=10)
    files = export_skills_prompts(sheets, output_dir=tmp_path, chunk_size=10)
    assert len(files) == 1
    content = files[0].read_text(encoding="utf-8")
    assert "Batch 1 of 1" in content

def test_export_returns_empty_when_no_status_column(tmp_path):
    mock = MagicMock()
    mock.read_sheet.return_value = pd.DataFrame([{"job_id": "x", "title": "T"}])
    files = export_skills_prompts(mock, output_dir=tmp_path, chunk_size=10)
    assert files == []
