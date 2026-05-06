import pandas as pd
import pytest
from job_analyser.dedup import normalize, make_job_id, is_duplicate


def test_normalize_lowercase():
    assert normalize("OpenAI") == "openai"


def test_normalize_strips_pte_ltd():
    result = normalize("Acme Pte. Ltd.")
    assert "pte" not in result
    assert "ltd" not in result
    assert "acme" in result


def test_normalize_strips_special_chars():
    assert normalize("Foo & Bar!") == "foo  bar"


def test_make_job_id_is_deterministic():
    assert make_job_id("AI Engineer", "OpenAI") == make_job_id("AI Engineer", "OpenAI")


def test_make_job_id_cross_platform_dedup():
    # Same company, different formatting → same job_id
    assert make_job_id("AI Engineer", "OpenAI Pte. Ltd.") == make_job_id("AI Engineer", "openai")


def test_is_duplicate_detects_match():
    df = pd.DataFrame({"job_id": [make_job_id("AI Engineer", "OpenAI")]})
    assert is_duplicate("AI Engineer", "OpenAI", df) is True


def test_is_duplicate_no_match():
    df = pd.DataFrame({"job_id": [make_job_id("Data Scientist", "Google")]})
    assert is_duplicate("AI Engineer", "OpenAI", df) is False


def test_is_duplicate_empty_dataframe():
    assert is_duplicate("AI Engineer", "OpenAI", pd.DataFrame()) is False
