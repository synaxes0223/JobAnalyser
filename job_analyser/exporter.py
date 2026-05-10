from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from job_analyser.sheets.client import SheetsClient
from job_analyser.aggregator import aggregate_skills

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
                f"**job_id:** {row.get('job_id', '')}",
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


def export_weights_prompt(
    sheets: SheetsClient,
    output_dir: Path | str = "exports",
) -> Path | None:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    skills_df = sheets.read_sheet("Skills_Breakdown")
    if skills_df.empty:
        return None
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
