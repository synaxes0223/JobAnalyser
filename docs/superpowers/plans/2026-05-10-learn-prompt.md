# Learn-Prompt Command + Process Message Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `python cli.py learn-prompt "Python"` command that generates a skill learning roadmap prompt file, and fix the misleading "Processed 0 jobs" message in the `process` command.

**Architecture:** Three focused changes: (1) `pipeline.py` returns a `trends_updated` bool alongside `processed`, (2) a new `export_learn_prompt` function added to `exporter.py` takes a skill name and Market_Trends DataFrame, validates the skill exists, and writes a structured prompt to `prompts/`, (3) `cli.py` wires up the new subcommand and uses the improved return value.

**Tech Stack:** Python stdlib (`pathlib`), pandas, pytest + unittest.mock

---

## File Map

| File | Change |
|---|---|
| `job_analyser/pipeline.py` | Return `trends_updated: bool` from `run_phase2` |
| `job_analyser/exporter.py` | Add `export_learn_prompt(skill_name, market_trends_df, output_dir)` |
| `cli.py` | Fix process message; add `learn-prompt` subcommand |
| `tests/test_pipeline.py` | Update existing test + add `trends_updated` test |
| `tests/test_exporter.py` | Add tests for `export_learn_prompt` |
| `.gitignore` | Add `prompts/` |

---

## Task 1: Fix `run_phase2` return value

**Files:**
- Modify: `tests/test_pipeline.py`
- Modify: `job_analyser/pipeline.py:121`
- Modify: `cli.py:39-41`

- [ ] **Step 1: Update existing test to expect the new key and add a second test**

In `tests/test_pipeline.py`, update `test_run_phase2_processes_pending_and_updates_trends` and add `test_run_phase2_trends_updated_true_when_skills_exist`:

```python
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```
pytest tests/test_pipeline.py -v -k "phase2"
```

Expected: `test_run_phase2_processes_pending_and_updates_trends` FAILS (KeyError `trends_updated`), `test_run_phase2_trends_updated_true_when_skills_exist` FAILS (same).

- [ ] **Step 3: Update `run_phase2` return value in `pipeline.py`**

Change line 121 from:
```python
    return {"processed": processed}
```
to:
```python
    return {"processed": processed, "trends_updated": bool(aggregated)}
```

- [ ] **Step 4: Run tests to confirm they pass**

```
pytest tests/test_pipeline.py -v -k "phase2"
```

Expected: both tests PASS.

- [ ] **Step 5: Fix the process message in `cli.py`**

Change the `elif args.command == "process":` block from:
```python
    elif args.command == "process":
        from job_analyser.pipeline import run_phase2
        try:
            result = run_phase2(config, sheets)
            print(f"Processed {result['processed']} jobs.")
        except KeyboardInterrupt:
            print("\nInterrupted. Progress saved to Sheets.")
```
to:
```python
    elif args.command == "process":
        from job_analyser.pipeline import run_phase2
        try:
            result = run_phase2(config, sheets)
            if result["trends_updated"]:
                print(f"Processed {result['processed']} new jobs, market trends updated.")
            else:
                print(f"Processed {result['processed']} new jobs.")
        except KeyboardInterrupt:
            print("\nInterrupted. Progress saved to Sheets.")
```

- [ ] **Step 6: Run full test suite to check for regressions**

```
pytest tests/ -v
```

Expected: all tests pass.

- [ ] **Step 7: Commit**

```bash
git add tests/test_pipeline.py job_analyser/pipeline.py cli.py
git commit -m "fix: process command now reports new jobs and trends-updated separately"
```

---

## Task 2: Add `export_learn_prompt` to `exporter.py`

**Files:**
- Modify: `tests/test_exporter.py`
- Modify: `job_analyser/exporter.py`

- [ ] **Step 1: Add tests for `export_learn_prompt` in `tests/test_exporter.py`**

Append to the end of `tests/test_exporter.py`:

```python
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```
pytest tests/test_exporter.py -v -k "learn_prompt"
```

Expected: all 7 new tests FAIL with `ImportError: cannot import name 'export_learn_prompt'`.

- [ ] **Step 3: Add `_LEARN_PROMPT` template and `export_learn_prompt` to `exporter.py`**

Add the following to `job_analyser/exporter.py` (after the existing `_WEIGHTS_SCHEMA` block, before `export_skills_prompts`):

```python
_LEARN_PROMPT = """\
You are a senior software engineer and technical mentor.

I want to learn **{skill_name}** from scratch and become job-ready.

Please provide:

1. **Why this skill matters** — a 2–3 sentence explanation of where and why \
this skill is used in industry.

2. **Learning roadmap** — break the journey into phases (Beginner → Intermediate \
→ Job-Ready). For each phase list the key concepts and topics to cover.

3. **Resources** — for each phase, recommend 2–3 resources (free and/or paid): \
official docs, online courses, books, or YouTube channels.

4. **Capstone project** — suggest one project I can build to demonstrate \
job-ready competency with {skill_name}.

5. **Interview prep** — list the top 5–10 topics or questions commonly tested \
for {skill_name} in technical interviews.

Be specific and actionable. Tailor the roadmap to someone aiming for a \
software engineering or data role in the current job market.
"""
```

Then add the function after `export_weights_prompt`:

```python
def export_learn_prompt(
    skill_name: str,
    market_trends_df: pd.DataFrame,
    output_dir: Path | str = "prompts",
) -> Path | None:
    """Write a learning roadmap prompt for skill_name. Returns None if skill not found."""
    if market_trends_df.empty or "skill_name" not in market_trends_df.columns:
        return None

    match = market_trends_df[
        market_trends_df["skill_name"].str.lower() == skill_name.lower()
    ]
    if match.empty:
        return None

    actual_name = match.iloc[0]["skill_name"]
    normalised = actual_name.lower().replace(" ", "_")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    path = output_dir / f"learn_{normalised}.md"
    path.write_text(_LEARN_PROMPT.format(skill_name=actual_name), encoding="utf-8")
    return path
```

- [ ] **Step 4: Run tests to confirm they pass**

```
pytest tests/test_exporter.py -v -k "learn_prompt"
```

Expected: all 7 tests PASS.

- [ ] **Step 5: Run full test suite to check for regressions**

```
pytest tests/ -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```bash
git add job_analyser/exporter.py tests/test_exporter.py
git commit -m "feat: add export_learn_prompt to generate skill learning roadmap prompt"
```

---

## Task 3: Wire up `learn-prompt` CLI subcommand

**Files:**
- Modify: `cli.py`
- Modify: `.gitignore`

- [ ] **Step 1: Add `prompts/` to `.gitignore`**

Append to `.gitignore`:
```
prompts/
```

- [ ] **Step 2: Add the `learn-prompt` subparser in `cli.py`**

In the `main()` function, after the `import_analysis_cmd` block (around line 22), add:

```python
    learn_prompt_cmd = sub.add_parser(
        "learn-prompt",
        help="Generate a learning roadmap prompt for a skill (paste into ChatGPT/Claude.ai)",
    )
    learn_prompt_cmd.add_argument("skill", help="Skill name, e.g. 'Python'")
```

- [ ] **Step 3: Add the `elif` handler for `learn-prompt` in `cli.py`**

After the `elif args.command == "import-analysis":` block, add:

```python
    elif args.command == "learn-prompt":
        from pathlib import Path
        from job_analyser.exporter import export_learn_prompt
        trends_df = sheets.read_sheet("Market_Trends")
        path = export_learn_prompt(args.skill, trends_df, output_dir=Path("prompts"))
        if path is None:
            if trends_df.empty or "skill_name" not in trends_df.columns:
                print("No market trends data yet. Run 'python cli.py process' first.")
            else:
                top10 = trends_df.nlargest(10, "priority_score")["skill_name"].tolist()
                print(f"Skill '{args.skill}' not found in Market_Trends.")
                print("Top skills by priority score:")
                for s in top10:
                    print(f"  - {s}")
        else:
            print(f"Learning prompt written to: {path}")
```

- [ ] **Step 4: Run full test suite to confirm no regressions**

```
pytest tests/ -v
```

Expected: all tests pass.

- [ ] **Step 5: Smoke test the CLI**

```
python cli.py learn-prompt --help
```

Expected output includes: `Generate a learning roadmap prompt for a skill`

- [ ] **Step 6: Commit**

```bash
git add cli.py .gitignore
git commit -m "feat: add learn-prompt CLI command to generate skill learning roadmap"
```
