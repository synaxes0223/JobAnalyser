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
