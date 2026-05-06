from __future__ import annotations

import re
import pandas as pd

from job_analyser.ai.base import LLMProvider
from job_analyser.models import WeightedSkill

_SALARY_RE = re.compile(r"[\d,]+")


def _parse_salary_midpoint(salary_str: str) -> float | None:
    if not salary_str or salary_str.strip().upper() == "N/A":
        return None
    nums = [float(n.replace(",", "")) for n in _SALARY_RE.findall(salary_str)]
    if not nums:
        return None
    return sum(nums) / len(nums)


def aggregate_skills(
    skills_df: pd.DataFrame, postings_df: pd.DataFrame
) -> list[dict]:
    if skills_df.empty:
        return []

    salary_map: dict[str, float] = {}
    for _, row in postings_df.iterrows():
        mid = _parse_salary_midpoint(str(row.get("salary_range", "")))
        if mid is not None:
            salary_map[row["job_id"]] = mid

    skills_df = skills_df.copy()
    skills_df["salary_midpoint"] = skills_df["job_id"].map(salary_map)

    aggregated: list[dict] = []
    for (skill_name, skill_type), group in skills_df.groupby(["skill_name", "skill_type"]):
        freq = len(group)
        salary_vals = group["salary_midpoint"].dropna()
        avg_salary = f"SGD {salary_vals.mean():,.0f}" if len(salary_vals) >= 2 else "N/A"
        aggregated.append(
            {
                "skill_name": skill_name,
                "skill_type": skill_type,
                "frequency": freq,
                "avg_salary": avg_salary,
            }
        )

    return sorted(aggregated, key=lambda x: x["frequency"], reverse=True)


def build_market_trends(
    aggregated: list[dict], llm: LLMProvider
) -> list[WeightedSkill]:
    return llm.assign_market_weights(aggregated)
