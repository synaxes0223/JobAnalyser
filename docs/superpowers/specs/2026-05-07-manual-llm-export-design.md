# Design: Manual LLM Export & Import

**Date:** 2026-05-07
**Status:** Approved

## Overview

Two new CLI commands that allow the pipeline to run without an LLM API key. `export-prompt` generates chunked markdown files the user pastes into ChatGPT/Claude.ai; `import-analysis` reads the saved LLM response and writes results to Google Sheets — following the same data path as the API-based pipeline.

## New CLI Commands

### `python cli.py export-prompt`

Reads the Postings sheet for pending jobs and the Skills_Breakdown sheet for aggregated skills, then writes prompt files into an `exports/` folder (created if absent).

**Skills prompts** (one or more, auto-chunked at 10 jobs each):
- `exports/skills_prompt_1.md`, `skills_prompt_2.md`, …
- Each file contains: instruction header, up to 10 job blocks (job_id, title, company, description), and the exact JSON schema the LLM must return

**Weights prompt** (one file, only generated if Skills_Breakdown has data):
- `exports/weights_prompt.md`
- Contains: instruction header, aggregated skill frequency/salary table, and the exact JSON schema the LLM must return

If there are no pending jobs, the skills prompts are skipped with a message. If Skills_Breakdown is empty, the weights prompt is skipped.

### `python cli.py import-analysis <file>`

Reads a plain text or markdown file containing the LLM's response. Extracts the first fenced JSON code block (` ```json ... ``` `). Auto-detects response type from JSON keys:
- Contains `job_id` → skills response → writes to Skills_Breakdown, marks postings processed
- Contains `skill_name` + `market_weight` → weights response → overwrites Market_Trends

Prints a summary: how many rows written, how many postings marked processed.

## Prompt File Format

### Skills prompt (`skills_prompt_N.md`)

```
# Job Skills Extraction — Batch N of M

Analyse each job posting below and extract skills. Return ONLY a JSON code block
in this exact schema — no prose before or after:

\`\`\`json
[
  {
    "job_id": "<keep exactly as given>",
    "hard_skills": ["skill1", "skill2"],
    "soft_skills": ["skill1"],
    "seniority_level": "Junior | Mid | Senior | Lead"
  }
]
\`\`\`

---

## Job 1
**job_id:** abc123
**Title:** AI Engineer
**Company:** TechCorp
**Description:**
<description text>

---
... (up to 10 jobs)
```

### Weights prompt (`weights_prompt.md`)

```
# Market Weight Assignment

Below is an aggregated skill table from job postings. Assign a market_weight (1–10)
and priority_score (float) to each skill. Return ONLY a JSON code block:

\`\`\`json
[
  {
    "skill_name": "Python",
    "skill_type": "hard",
    "market_weight": 8,
    "priority_score": 7.5
  }
]
\`\`\`

---

| skill_name | skill_type | frequency | avg_salary |
|---|---|---|---|
| Python | hard | 12 | SGD 7,000 |
...
```

## Data Flow

```
export-prompt
  Postings (pending)  ──► skills_prompt_1.md … skills_prompt_N.md
  Skills_Breakdown    ──► weights_prompt.md

[user pastes into ChatGPT, saves response to a .txt or .md file]

import-analysis <file>
  skills response ──► Skills_Breakdown rows + Postings status=processed
  weights response ──► Market_Trends (overwrite)
```

## Reuse of Existing Code

`export_weights_prompt()` calls the existing `aggregate_skills(skills_df, postings_df)` from `aggregator.py` to build the skill table — no duplicate aggregation logic.

## New Files

| File | Purpose |
|---|---|
| `job_analyser/exporter.py` | `export_skills_prompts()`, `export_weights_prompt()` |
| `job_analyser/importer_analysis.py` | `import_analysis_file()` — parse + write |

`cli.py` gets two new subcommands wired to these functions.

## Error Handling

- No pending jobs → print message, skip skills export, still generate weights prompt if data exists
- No Skills_Breakdown data → print message, skip weights prompt
- Import file has no JSON block → raise clear error: "No JSON code block found in file"
- Import JSON is wrong schema → raise clear error listing which keys were missing
- Duplicate skill rows on re-import → append regardless (same behaviour as API pipeline; dedup is not applied to Skills_Breakdown)

## Testing

- `tests/test_exporter.py` — mock sheets data, assert correct number of files generated, assert job_id present in output, assert chunk boundaries
- `tests/test_importer_analysis.py` — parse skills JSON, parse weights JSON, assert sheets calls match expected rows, test missing-block error
