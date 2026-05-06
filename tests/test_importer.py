import pandas as pd
import pytest
from pathlib import Path
from job_analyser.importer import import_from_file


def test_import_from_csv(tmp_path):
    csv_file = tmp_path / "jobs.csv"
    pd.DataFrame([{
        "title": "AI Engineer",
        "company": "Test Corp",
        "source_url": "https://example.com",
        "salary_range": "SGD 5,000 - 8,000",
        "description": "Build AI systems",
    }]).to_csv(csv_file, index=False)

    result = import_from_file(str(csv_file))

    assert len(result) == 1
    assert result[0].title == "AI Engineer"
    assert result[0].company == "Test Corp"
    assert result[0].salary_range == "SGD 5,000 - 8,000"


def test_import_from_excel(tmp_path):
    xlsx_file = tmp_path / "jobs.xlsx"
    pd.DataFrame([{
        "title": "ML Engineer",
        "company": "AI Corp",
        "source_url": "",
        "salary_range": "N/A",
        "description": "Train models",
    }]).to_excel(xlsx_file, index=False)

    result = import_from_file(str(xlsx_file))

    assert len(result) == 1
    assert result[0].title == "ML Engineer"


def test_import_skips_rows_with_missing_title(tmp_path):
    csv_file = tmp_path / "jobs.csv"
    pd.DataFrame([{"title": "", "company": "Test Corp", "description": "x"}]).to_csv(
        csv_file, index=False
    )
    result = import_from_file(str(csv_file))
    assert len(result) == 0


def test_import_skips_rows_with_missing_company(tmp_path):
    csv_file = tmp_path / "jobs.csv"
    pd.DataFrame([{"title": "AI Engineer", "company": "", "description": "x"}]).to_csv(
        csv_file, index=False
    )
    result = import_from_file(str(csv_file))
    assert len(result) == 0


def test_import_raises_on_unsupported_format(tmp_path):
    bad_file = tmp_path / "jobs.txt"
    bad_file.write_text("bad")
    with pytest.raises(ValueError, match="Unsupported"):
        import_from_file(str(bad_file))
