import pandas as pd
import pytest
from unittest.mock import MagicMock
from job_analyser.aggregator import aggregate_skills, build_market_trends, _parse_salary_midpoint
from job_analyser.models import WeightedSkill


def test_parse_salary_midpoint_range():
    assert _parse_salary_midpoint("SGD 5,000 - 8,000") == pytest.approx(6500.0)


def test_parse_salary_midpoint_single_number():
    assert _parse_salary_midpoint("SGD 6,000") == pytest.approx(6000.0)


def test_parse_salary_midpoint_na():
    assert _parse_salary_midpoint("N/A") is None


def test_parse_salary_midpoint_empty():
    assert _parse_salary_midpoint("") is None


def test_aggregate_skills_counts_frequency():
    skills_df = pd.DataFrame([
        {"job_id": "a", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Senior"},
        {"job_id": "b", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Mid"},
        {"job_id": "c", "skill_name": "SQL", "skill_type": "hard", "seniority_level": "Junior"},
    ])
    postings_df = pd.DataFrame([
        {"job_id": "a", "salary_range": "SGD 8,000 - 12,000"},
        {"job_id": "b", "salary_range": "SGD 6,000 - 8,000"},
        {"job_id": "c", "salary_range": "N/A"},
    ])
    result = aggregate_skills(skills_df, postings_df)
    python_row = next(r for r in result if r["skill_name"] == "Python")
    assert python_row["frequency"] == 2
    assert python_row["avg_salary"] == "SGD 8,500"


def test_aggregate_skills_na_when_insufficient_salary_data():
    skills_df = pd.DataFrame([
        {"job_id": "a", "skill_name": "SQL", "skill_type": "hard", "seniority_level": "Junior"},
    ])
    postings_df = pd.DataFrame([{"job_id": "a", "salary_range": "N/A"}])
    result = aggregate_skills(skills_df, postings_df)
    assert result[0]["avg_salary"] == "N/A"


def test_aggregate_skills_empty():
    assert aggregate_skills(pd.DataFrame(), pd.DataFrame()) == []


def test_build_market_trends_delegates_to_llm():
    mock_llm = MagicMock()
    mock_llm.assign_market_weights.return_value = [
        WeightedSkill("Python", "hard", 2, "SGD 8,500", 9, 18.0)
    ]
    aggregated = [
        {"skill_name": "Python", "skill_type": "hard", "frequency": 2, "avg_salary": "SGD 8,500"}
    ]
    result = build_market_trends(aggregated, mock_llm)
    assert result[0].market_weight == 9
    mock_llm.assign_market_weights.assert_called_once_with(aggregated)
