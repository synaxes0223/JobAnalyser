# Manual LLM Export & Import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `export-prompt` and `import-analysis` CLI commands so the pipeline works without an LLM API key — export generates chunked markdown files to paste into ChatGPT/Claude.ai, import reads the response back and writes to Google Sheets.

**Architecture:** Two new modules (`exporter.py`, `importer_analysis.py`) wired into `cli.py` as subcommands. The exporter reads from Sheets and writes `.md` files to `exports/`; the importer parses a fenced JSON block from a saved LLM response file and writes to Sheets via the same path as the API pipeline.

**Tech Stack:** Python stdlib (`re`, `json`, `pathlib`), pandas (already in requirements), existing `aggregator.aggregate_skills()`, existing `SheetsClient`.

---

## File Map

| Action | File |
|---|---|
| Create | `job_analyser/exporter.py` |
| Create | `job_analyser/importer_analysis.py` |
| Create | `tests/test_exporter.py` |
| Create | `tests/test_importer_analysis.py` |
| Modify | `cli.py` — add two subcommands |

---

### Task 1: Exporter — skills prompts

**Files:**
- Create: `job_analyser/exporter.py`
- Create: `tests/test_exporter.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_exporter.py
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```
pytest tests/test_exporter.py -v
```

Expected: `ImportError` or `ModuleNotFoundError` for `job_analyser.exporter`.

- [ ] **Step 3: Implement `export_skills_prompts()`**

Create `job_analyser/exporter.py`:

```python
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from job_analyser.sheets.client import SheetsClient

_SKILLS_SCHEMA = """\
```json
[
  {
    "job_id": "<keep exactly as given>",
    "hard_skills": ["skill1", "skill2"],
    "soft_skills": ["skill1"],
    "seniority_level": "Junior | Mid | Senior | Lead"
  }
]
```"""

_WEIGHTS_SCHEMA = """\
```json
[
  {
    "skill_name": "Python",
    "skill_type": "hard",
    "market_weight": 8,
    "priority_score": 7.5
  }
]
```"""


def export_skills_prompts(
    sheets: SheetsClient,
    output_dir: Path | str = "exports",
    chunk_size: int = 10,
) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    df = sheets.read_sheet("Postings")
    if df.empty or "status" not in df.columns:
        return []
    pending = df[df["status"] == "pending"].reset_index(drop=True)
    if pending.empty:
        return []

    total_chunks = math.ceil(len(pending) / chunk_size)
    files: list[Path] = []

    for chunk_idx in range(total_chunks):
        batch_num = chunk_idx + 1
        chunk = pending.iloc[chunk_idx * chunk_size : (chunk_idx + 1) * chunk_size]
        lines: list[str] = [
            f"# Job Skills Extraction — Batch {batch_num} of {total_chunks}",
            "",
            "Analyse each job posting below and extract skills. "
            "Return ONLY a JSON code block in this exact schema — no prose before or after:",
            "",
            _SKILLS_SCHEMA,
            "",
            "---",
            "",
        ]

        for i, (_, row) in enumerate(chunk.iterrows(), start=1):
            lines += [
                f"## Job {i}",
                f"**job_id:** {row['job_id']}",
                f"**Title:** {row.get('title', '')}",
                f"**Company:** {row.get('company', '')}",
                "**Description:**",
                str(row.get("description", "")),
                "",
                "---",
                "",
            ]

        path = output_dir / f"skills_prompt_{batch_num}.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        files.append(path)

    return files
```

- [ ] **Step 4: Run tests to confirm they pass**

```
pytest tests/test_exporter.py -v
```

Expected: all 5 tests pass.

- [ ] **Step 5: Commit**

```
git add job_analyser/exporter.py tests/test_exporter.py
git commit -m "feat: add export_skills_prompts"
```

---

### Task 2: Exporter — weights prompt

**Files:**
- Modify: `job_analyser/exporter.py` — add `export_weights_prompt()`
- Modify: `tests/test_exporter.py` — add weights tests

- [ ] **Step 1: Write failing tests**

Add to `tests/test_exporter.py`:

```python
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```
pytest tests/test_exporter.py::test_export_weights_creates_file -v
```

Expected: `ImportError` for `export_weights_prompt`.

- [ ] **Step 3: Implement `export_weights_prompt()`**

First, add the missing import at the top of `job_analyser/exporter.py` (after the existing imports):

```python
from job_analyser.aggregator import aggregate_skills
```

Then append the function to the bottom of `job_analyser/exporter.py`:

```python


def export_weights_prompt(
    sheets: SheetsClient,
    output_dir: Path | str = "exports",
) -> Path | None:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    skills_df = sheets.read_sheet("Skills_Breakdown")
    postings_df = sheets.read_sheet("Postings")
    aggregated = aggregate_skills(skills_df, postings_df)

    if not aggregated:
        return None

    rows_md = "\n".join(
        f"| {a['skill_name']} | {a['skill_type']} | {a['frequency']} | {a['avg_salary']} |"
        for a in aggregated
    )

    lines: list[str] = [
        "# Market Weight Assignment",
        "",
        "Below is an aggregated skill table from job postings. "
        "For each skill assign a market_weight (1–10, how in-demand this skill is) "
        "and a priority_score (float = frequency × market_weight / 10). "
        "Return ONLY a JSON code block — no prose before or after:",
        "",
        _WEIGHTS_SCHEMA,
        "",
        "---",
        "",
        "| skill_name | skill_type | frequency | avg_salary |",
        "|---|---|---|---|",
        rows_md,
    ]

    path = output_dir / "weights_prompt.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
```

- [ ] **Step 4: Run all exporter tests**

```
pytest tests/test_exporter.py -v
```

Expected: all 8 tests pass.

- [ ] **Step 5: Commit**

```
git add job_analyser/exporter.py tests/test_exporter.py
git commit -m "feat: add export_weights_prompt"
```

---

### Task 3: Importer — parse and write skills response

**Files:**
- Create: `job_analyser/importer_analysis.py`
- Create: `tests/test_importer_analysis.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_importer_analysis.py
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```
pytest tests/test_importer_analysis.py -v
```

Expected: `ImportError` for `job_analyser.importer_analysis`.

- [ ] **Step 3: Implement `import_analysis_file()`**

Create `job_analyser/importer_analysis.py`:

```python
from __future__ import annotations

import json
import re
from pathlib import Path

from job_analyser.sheets.client import SheetsClient
from job_analyser.sheets.schema import MARKET_TRENDS_COLS

_JSON_BLOCK_RE = re.compile(r"```json\s*([\s\S]+?)\s*```", re.IGNORECASE)


def _extract_json(text: str) -> list:
    match = _JSON_BLOCK_RE.search(text)
    if not match:
        raise ValueError("No JSON code block found in file")
    return json.loads(match.group(1))


def _is_skills(items: list) -> bool:
    return bool(items) and "job_id" in items[0]


def _is_weights(items: list) -> bool:
    return bool(items) and "skill_name" in items[0] and "market_weight" in items[0]


def import_analysis_file(file_path: str, sheets: SheetsClient) -> dict:
    text = Path(file_path).read_text(encoding="utf-8")
    items = _extract_json(text)

    if not items:
        return {"type": "empty", "postings_marked": 0, "rows_written": 0}

    if _is_skills(items):
        return _import_skills(items, sheets)
    elif _is_weights(items):
        return _import_weights(items, sheets)
    else:
        keys = list(items[0].keys())
        raise ValueError(f"Unrecognised JSON schema — found keys: {keys}")


def _import_skills(items: list, sheets: SheetsClient) -> dict:
    postings_marked = 0
    rows_written = 0

    for entry in items:
        job_id = entry.get("job_id", "")
        hard_skills = entry.get("hard_skills", [])
        soft_skills = entry.get("soft_skills", [])
        seniority = entry.get("seniority_level", "")

        rows = [
            [job_id, skill, "hard", seniority] for skill in hard_skills
        ] + [
            [job_id, skill, "soft", seniority] for skill in soft_skills
        ]

        if rows:
            sheets.append_rows("Skills_Breakdown", rows)
            rows_written += len(rows)

        sheets.update_cell_by_job_id("Postings", job_id, "status", "processed")
        postings_marked += 1

    return {"type": "skills", "postings_marked": postings_marked, "rows_written": rows_written}


def _import_weights(items: list, sheets: SheetsClient) -> dict:
    rows = sorted(
        [
            [
                w["skill_name"], w["skill_type"],
                w.get("frequency", ""), w.get("avg_salary", "N/A"),
                w["market_weight"], w["priority_score"],
            ]
            for w in items
        ],
        key=lambda r: r[5],
        reverse=True,
    )
    sheets.overwrite_sheet("Market_Trends", MARKET_TRENDS_COLS, rows)
    return {"type": "weights", "rows_written": len(rows)}
```

- [ ] **Step 4: Run tests to confirm they pass**

```
pytest tests/test_importer_analysis.py -v
```

Expected: all 5 tests pass.

- [ ] **Step 5: Commit**

```
git add job_analyser/importer_analysis.py tests/test_importer_analysis.py
git commit -m "feat: add import_analysis_file"
```

---

### Task 4: Wire into CLI

**Files:**
- Modify: `cli.py`

- [ ] **Step 1: Add the two subcommands**

Open `cli.py`. Replace the `sub` block and `main()` body so it includes the two new commands. The full updated file:

```python
import argparse
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Job Analyser — scrape and analyse job market trends")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("scrape", help="Phase 1: scrape job postings into Postings sheet")
    sub.add_parser("process", help="Phase 2: run LLM extraction and update Market_Trends")
    sub.add_parser("full", help="Run scrape then process (daily automation entry point)")

    import_cmd = sub.add_parser("import", help="Import jobs from a CSV or Excel file")
    import_cmd.add_argument("file", help="Path to .csv or .xlsx file")

    sub.add_parser("export-prompt", help="Export pending jobs as LLM prompt files to exports/")

    import_analysis_cmd = sub.add_parser("import-analysis", help="Import LLM response file into Sheets")
    import_analysis_cmd.add_argument("file", help="Path to saved LLM response (.txt or .md)")

    args = parser.parse_args()

    from job_analyser.config import load_config
    from job_analyser.sheets.client import SheetsClient

    config = load_config()
    sheets = SheetsClient(config.apps_script_url)

    if args.command == "scrape":
        from job_analyser.pipeline import run_phase1
        result = run_phase1(config, sheets)
        print(f"Scraped {result['jobs_found']} new jobs.")
        if result["errors"]:
            print(f"Errors: {result['errors']}")

    elif args.command == "process":
        from job_analyser.pipeline import run_phase2
        result = run_phase2(config, sheets)
        print(f"Processed {result['processed']} jobs.")

    elif args.command == "full":
        from job_analyser.pipeline import run_full
        run_full(config)
        print("Full pipeline complete.")

    elif args.command == "import":
        from job_analyser.importer import import_from_file
        from job_analyser.dedup import is_duplicate
        postings = import_from_file(args.file)
        existing = sheets.read_sheet("Postings")
        new_rows = [
            [p.job_id, p.source_url, p.title, p.company,
             p.salary_range, p.description, str(p.date_scraped), p.status]
            for p in postings
            if not is_duplicate(p.title, p.company, existing)
        ]
        if new_rows:
            sheets.append_rows("Postings", new_rows)
        print(f"Imported {len(new_rows)} new jobs from {args.file}.")

    elif args.command == "export-prompt":
        from pathlib import Path
        from job_analyser.exporter import export_skills_prompts, export_weights_prompt
        skills_files = export_skills_prompts(sheets, output_dir=Path("exports"))
        if skills_files:
            print(f"Exported {len(skills_files)} skills prompt file(s):")
            for f in skills_files:
                print(f"  {f}")
        else:
            print("No pending jobs to export.")
        weights_file = export_weights_prompt(sheets, output_dir=Path("exports"))
        if weights_file:
            print(f"Exported weights prompt: {weights_file}")
        else:
            print("No skills data yet — run import-analysis on skills responses first.")

    elif args.command == "import-analysis":
        from job_analyser.importer_analysis import import_analysis_file
        result = import_analysis_file(args.file, sheets)
        if result["type"] == "skills":
            print(f"Skills imported: {result['rows_written']} skill rows written, "
                  f"{result['postings_marked']} postings marked processed.")
        elif result["type"] == "weights":
            print(f"Market Trends updated: {result['rows_written']} skills ranked.")
        else:
            print("File was empty — nothing written.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Smoke-test the CLI help**

```
python cli.py --help
```

Expected output includes `export-prompt` and `import-analysis` in the command list.

- [ ] **Step 3: Run full test suite**

```
pytest tests/ -v
```

Expected: all tests pass (39 existing + 13 new = 52 total).

- [ ] **Step 4: Commit**

```
git add cli.py
git commit -m "feat: wire export-prompt and import-analysis into CLI"
```

---

### Task 5: Update README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Add the two new commands to the Usage section**

In `README.md`, find the `## Usage` section and add below the existing commands:

```markdown
# Export pending jobs as prompt files (no API key needed)
python cli.py export-prompt

# Import the LLM response back into Sheets
python cli.py import-analysis exports/response_1.md
```

- [ ] **Step 2: Add a "No API key?" section**

Add this section after `## Usage`:

````markdown
## No API key? Manual LLM workflow

If you don't have an LLM API key, use the manual workflow:

1. **Export** — generates prompt files in `exports/`:
   ```
   python cli.py export-prompt
   ```
   This creates `exports/skills_prompt_1.md` (and more if you have >10 pending jobs), plus `exports/weights_prompt.md` if skills data exists.

2. **Paste** — open each `skills_prompt_N.md` file, copy the entire contents, and paste into [ChatGPT](https://chat.openai.com) or [Claude.ai](https://claude.ai). Save the response to a file (e.g. `exports/response_1.md`).

3. **Import** — feed each response back:
   ```
   python cli.py import-analysis exports/response_1.md
   ```
   Repeat for each batch. Then do the same for the weights prompt once all skills are imported.
````

- [ ] **Step 3: Commit**

```
git add README.md
git commit -m "docs: add manual LLM workflow to README"
```
