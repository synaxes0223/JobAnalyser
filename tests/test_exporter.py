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

from job_analyser.exporter import export_weights_prompt

def _mock_sheets_with_skills():
    mock = MagicMock()
    mock.read_sheet.side_effect = lambda name: {
        "Skills_Breakdown": pd.DataFrame([
            {"job_id": "id0", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Mid"},
            {"job_id": "id0", "skill_name": "SQL", "skill_type": "hard", "seniority_level": "Mid"},
            {"job_id": "id1", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Senior"},
        ]),
        "Postings": pd.DataFrame([
            {"job_id": "id0", "salary_range": "SGD 5,000 - 7,000"},
            {"job_id": "id1", "salary_range": "SGD 6,000 - 8,000"},
        ]),
    }.get(name, pd.DataFrame())
    return mock

def test_export_weights_creates_file(tmp_path):
    sheets = _mock_sheets_with_skills()
    path = export_weights_prompt(sheets, output_dir=tmp_path)
    assert path is not None
    assert path.exists()

def test_export_weights_contains_skill_table(tmp_path):
    sheets = _mock_sheets_with_skills()
    path = export_weights_prompt(sheets, output_dir=tmp_path)
    content = path.read_text(encoding="utf-8")
    assert "Python" in content
    assert "market_weight" in content

def test_export_weights_returns_none_when_no_skills(tmp_path):
    mock = MagicMock()
    mock.read_sheet.return_value = pd.DataFrame()
    path = export_weights_prompt(mock, output_dir=tmp_path)
    assert path is None

def test_export_weights_table_contains_na_salary_row(tmp_path):
    mock = MagicMock()
    mock.read_sheet.side_effect = lambda name: {
        "Skills_Breakdown": pd.DataFrame([
            {"job_id": "id0", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Mid"},
        ]),
        "Postings": pd.DataFrame([
            {"job_id": "id0", "salary_range": "N/A"},
        ]),
    }.get(name, pd.DataFrame())
    path = export_weights_prompt(mock, output_dir=tmp_path)
    content = path.read_text(encoding="utf-8")
    assert "Python" in content
    assert "N/A" in content

from job_analyser.exporter import export_learn_prompt

def _trends_df():
    return pd.DataFrame([
        {"skill_name": "Python", "skill_type": "hard", "frequency": 50,
         "avg_salary": "SGD 8,000", "market_weight": 9, "priority_score": 450.0},
        {"skill_name": "Machine Learning", "skill_type": "hard", "frequency": 20,
         "avg_salary": "SGD 9,000", "market_weight": 8, "priority_score": 160.0},
    ])

def test_export_learn_prompt_creates_file(tmp_path):
    path = export_learn_prompt("Python", _trends_df(), output_dir=tmp_path)
    assert path is not None
    assert path.exists()

def test_export_learn_prompt_filename_is_normalised(tmp_path):
    path = export_learn_prompt("Python", _trends_df(), output_dir=tmp_path)
    assert path.name == "learn_python.md"

def test_export_learn_prompt_spaces_normalised_in_filename(tmp_path):
    path = export_learn_prompt("Machine Learning", _trends_df(), output_dir=tmp_path)
    assert path is not None
    assert path.name == "learn_machine_learning.md"

def test_export_learn_prompt_case_insensitive_match(tmp_path):
    path = export_learn_prompt("python", _trends_df(), output_dir=tmp_path)
    assert path is not None
    content = path.read_text(encoding="utf-8")
    assert "Python" in content  # canonical casing from DataFrame, not caller's lowercase

def test_export_learn_prompt_skill_name_in_content(tmp_path):
    path = export_learn_prompt("Python", _trends_df(), output_dir=tmp_path)
    content = path.read_text(encoding="utf-8")
    assert "Python" in content

def test_export_learn_prompt_returns_none_when_skill_not_found(tmp_path):
    path = export_learn_prompt("COBOL", _trends_df(), output_dir=tmp_path)
    assert path is None

def test_export_learn_prompt_returns_none_when_empty_df(tmp_path):
    path = export_learn_prompt("Python", pd.DataFrame(), output_dir=tmp_path)
    assert path is None
