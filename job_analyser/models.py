from dataclasses import dataclass
from datetime import date


@dataclass
class JobPosting:
    job_id: str
    source_url: str
    title: str
    company: str
    salary_range: str
    description: str
    date_scraped: date
    status: str = "pending"


@dataclass
class SkillsResult:
    hard_skills: list[str]
    soft_skills: list[str]
    seniority_level: str  # Junior | Mid | Senior | Lead


@dataclass
class WeightedSkill:
    skill_name: str
    skill_type: str       # hard | soft
    frequency: int
    avg_salary: str
    market_weight: int    # 1–10
    priority_score: float  # frequency * market_weight
