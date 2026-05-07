import json
import pytest
from unittest.mock import MagicMock, call
from job_analyser.importer_analysis import import_analysis_file

def _skills_response(items):
    return f"Here is the analysis:\n\n```json\n{json.dumps(items)}\n```\n"

def _weights_response(items):
    return f"```json\n{json.dumps(items)}\n```\n"

def _skills_items():
    return [
        {"job_id": "abc", "hard_skills": ["Python", "SQL"],
         "soft_skills": ["Communication"], "seniority_level": "Mid"},
        {"job_id": "def", "hard_skills": ["Java"],
         "soft_skills": [], "seniority_level": "Senior"},
    ]

def _weights_items():
    return [
        {"skill_name": "Python", "skill_type": "hard",
         "market_weight": 8, "priority_score": 7.5},
        {"skill_name": "SQL", "skill_type": "hard",
         "market_weight": 6, "priority_score": 5.0},
    ]

def test_import_skills_writes_to_skills_breakdown(tmp_path):
    f = tmp_path / "response.md"
    f.write_text(_skills_response(_skills_items()), encoding="utf-8")
    mock_sheets = MagicMock()

    result = import_analysis_file(str(f), mock_sheets)

    assert result["type"] == "skills"
    assert result["postings_marked"] == 2
    # 3 skill rows for abc + 1 for def = 4 rows total
    calls = mock_sheets.append_rows.call_args_list
    all_rows = [row for c in calls for row in c[0][1]]
    assert len(all_rows) == 4

def test_import_skills_marks_postings_processed(tmp_path):
    f = tmp_path / "response.md"
    f.write_text(_skills_response(_skills_items()), encoding="utf-8")
    mock_sheets = MagicMock()

    import_analysis_file(str(f), mock_sheets)

    update_calls = mock_sheets.update_cell_by_job_id.call_args_list
    job_ids_updated = [c[0][1] for c in update_calls]
    assert "abc" in job_ids_updated
    assert "def" in job_ids_updated

def test_import_weights_overwrites_market_trends(tmp_path):
    f = tmp_path / "response.md"
    f.write_text(_weights_response(_weights_items()), encoding="utf-8")
    mock_sheets = MagicMock()

    result = import_analysis_file(str(f), mock_sheets)

    assert result["type"] == "weights"
    mock_sheets.overwrite_sheet.assert_called_once()
    name, headers, rows = mock_sheets.overwrite_sheet.call_args[0]
    assert name == "Market_Trends"
    assert len(rows) == 2

def test_import_raises_when_no_json_block(tmp_path):
    f = tmp_path / "response.md"
    f.write_text("Some text without a json block.", encoding="utf-8")
    mock_sheets = MagicMock()

    with pytest.raises(ValueError, match="No JSON code block found"):
        import_analysis_file(str(f), mock_sheets)

def test_import_raises_on_wrong_schema(tmp_path):
    f = tmp_path / "response.md"
    f.write_text("```json\n[{\"wrong_key\": 1}]\n```", encoding="utf-8")
    mock_sheets = MagicMock()

    with pytest.raises(ValueError, match="Unrecognised JSON schema"):
        import_analysis_file(str(f), mock_sheets)


def test_import_weights_sorted_by_priority_score(tmp_path):
    items = [
        {"skill_name": "SQL", "skill_type": "hard", "market_weight": 6, "priority_score": 5.0},
        {"skill_name": "Python", "skill_type": "hard", "market_weight": 8, "priority_score": 7.5},
    ]
    f = tmp_path / "response.md"
    f.write_text(_weights_response(items), encoding="utf-8")
    mock_sheets = MagicMock()

    import_analysis_file(str(f), mock_sheets)

    _, _, rows = mock_sheets.overwrite_sheet.call_args[0]
    assert rows[0][0] == "Python"   # higher priority_score comes first
    assert rows[1][0] == "SQL"


def test_import_empty_json_list_returns_empty(tmp_path):
    f = tmp_path / "response.md"
    f.write_text("```json\n[]\n```", encoding="utf-8")
    mock_sheets = MagicMock()

    result = import_analysis_file(str(f), mock_sheets)

    assert result["type"] == "empty"
    mock_sheets.append_rows.assert_not_called()
    mock_sheets.overwrite_sheet.assert_not_called()


def test_import_skills_no_rows_when_no_skills(tmp_path):
    items = [{"job_id": "xyz", "hard_skills": [], "soft_skills": [], "seniority_level": "Mid"}]
    f = tmp_path / "response.md"
    f.write_text(_skills_response(items), encoding="utf-8")
    mock_sheets = MagicMock()

    result = import_analysis_file(str(f), mock_sheets)

    assert result["postings_marked"] == 1
    assert result["rows_written"] == 0
    mock_sheets.append_rows.assert_not_called()
    mock_sheets.update_cell_by_job_id.assert_called_once()
