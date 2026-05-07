POSTINGS_COLS = [
    "job_id", "source_url", "title", "company",
    "salary_range", "description", "date_scraped", "status",
]
SKILLS_BREAKDOWN_COLS = ["job_id", "skill_name", "skill_type", "seniority_level"]
MARKET_TRENDS_COLS = [
    "skill_name", "skill_type", "frequency",
    "avg_salary", "market_weight", "priority_score",
]
LOGS_COLS = ["timestamp", "run_phase", "status", "jobs_found", "jobs_processed", "errors"]
CONFIG_COLS = ["keyword", "source_url", "ai_prompt_version", "status", "source"]
