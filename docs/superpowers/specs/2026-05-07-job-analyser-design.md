# Job Analyser — Design Spec
**Date:** 2026-05-07

## Overview

A personal Python tool that automates collection and analysis of job postings to identify market trends. It scrapes job listings, extracts skills via an LLM, stores everything in Google Sheets, and runs unattended on a daily schedule.

---

## Architecture

### Project Structure

```
job_analyser/
├── scraper/
│   ├── base.py                # Abstract BaseScraper interface
│   └── mycareersfuture.py     # MCF implementation (Scrapling DynamicFetcher)
├── ai/
│   ├── base.py                # Abstract LLMProvider interface
│   ├── anthropic_provider.py  # Claude implementation
│   └── openai_provider.py     # OpenAI implementation
├── sheets/
│   ├── client.py              # gspread wrapper (read, append, delete)
│   └── schema.py              # Column definitions for each sheet
├── config.py                  # Loads env vars + Config sheet settings
├── dedup.py                   # Normalization + duplicate detection
├── importer.py                # CSV/Excel → JobPosting list
├── processor.py               # Per-job LLM skill extraction
├── aggregator.py              # Frequency count + batch Market Weight LLM call
└── pipeline.py                # run_phase1(), run_phase2(), run_full()
cli.py                         # argparse entrypoint: scrape / process / import / full
requirements.txt
.env.example
```

### Data Models

```python
@dataclass
class JobPosting:
    job_id: str           # sha256(title_normalized + company_normalized)
    source_url: str
    title: str
    company: str
    salary_range: str     # "N/A" if not listed
    description: str
    date_scraped: date
    status: str           # pending | processed | failed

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
    priority_score: float # derived: frequency * market_weight
```

---

## Data Flow

### Phase 1 — Scrape (`python cli.py scrape`)

1. Load active keywords + source URLs from Config sheet (`Status = active`)
2. For each keyword → `MCFScraper.scrape(keyword)` → list of `JobPosting`
3. For each posting: normalize company + title → check Postings sheet for duplicate → skip if exists
4. Generate `job_id` as `sha256(title_normalized + company_normalized)`
5. Append new postings to **Postings** sheet with `status = pending`
6. Log counts + any errors to **Logs** sheet
7. Scraper failures are caught per-keyword: log and continue, never crash the full run

### Phase 2 — Process (`python cli.py process`)

1. Read Postings rows where `status = pending`
2. For each job → send `(title, description)` to `LLMProvider.extract_skills()` → `SkillsResult` JSON
3. Write skills to **Skills_Breakdown** sheet (one row per skill, linked by `job_id`)
4. Update Postings row `status` to `processed` (or `failed` on error)
5. Aggregate across all active postings: skill frequency, avg salary per skill
6. Second LLM call: send aggregated table → `LLMProvider.assign_market_weights()` → market weights 1–10 per skill
7. Overwrite **Market_Trends** sheet with final `WeightedSkill` rows
8. Purge rows older than 6 months from Postings + Skills_Breakdown
9. Log completion to **Logs** sheet

`run_full()` calls phase 1 then phase 2 — this is what the daily Task Scheduler runs.

---

## Google Sheets Schema

| Sheet | Columns |
|---|---|
| **Postings** | job_id, source_url, title, company, salary_range, description, date_scraped, status |
| **Skills_Breakdown** | job_id, skill_name, skill_type (hard/soft), seniority_level |
| **Market_Trends** | skill_name, skill_type, frequency, avg_salary, market_weight, priority_score |

> **avg_salary note:** Salary ranges are stored as raw strings (e.g., "SGD 5,000 – 8,000" or "N/A"). The aggregator extracts the midpoint numeric value where parseable, averages across jobs with valid salary data, and stores "N/A" when fewer than 2 data points exist for a skill.
| **Logs** | timestamp, run_phase, status, jobs_found, jobs_processed, errors |
| **Config** | keyword, source_url, ai_prompt_version, status |

---

## LLM Provider Interface

```python
class LLMProvider(ABC):
    def extract_skills(self, title: str, description: str) -> SkillsResult: ...
    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]: ...
```

`AnthropicProvider` and `OpenAIProvider` each implement this interface. Active provider is selected from the `LLM_PROVIDER` env var (`anthropic` or `openai`), defaulting to `anthropic`.

**Prompt 1 — Skill Extraction** (template version stored in Config sheet):
> Given this job title and description, return a JSON object with keys: `hard_skills` (list of strings), `soft_skills` (list of strings), `seniority_level` (one of: Junior, Mid, Senior, Lead).

**Prompt 2 — Market Weight Assignment** (one call per run, after aggregation):
> Given this table of skills with frequency and average salary data, assign a `market_weight` integer from 1–10 to each skill, where 10 means the skill appears most often in senior or high-salary roles. Return a JSON array with `skill_name` and `market_weight` per entry.

Both prompts enforce JSON output. OpenAI uses `response_format: json_object`; Anthropic uses a structured system prompt with response parsing.

---

## Configuration

### Environment Variables (`.env`, never committed)

```
LLM_PROVIDER=anthropic          # or openai
ANTHROPIC_API_KEY=...
OPENAI_API_KEY=...
GOOGLE_SHEETS_ID=...
GOOGLE_CREDENTIALS_PATH=credentials.json
```

### Config Sheet

Editable at runtime without touching code. Only rows with `Status = active` are scraped.

### Automation (Windows Task Scheduler)

- Trigger: Daily at fixed time
- Action: `python cli.py full`
- Working directory: project root (so `.env` and `credentials.json` resolve correctly)

---

## Deduplication

- **Rule:** If `normalize(company) + normalize(title)` already exists in Postings, skip the entry.
- **Normalization:** Lowercase + strip special characters and common suffixes (e.g., "Pte. Ltd.", "Inc.", "Corp.").
- **Cross-platform:** Because dedup is based on company + title (not URL), the same job posted on both MCF and JobStreet will be caught once JobStreet is added.
- **Safe default:** If the dedup check itself fails, treat as non-duplicate — prefer a duplicate entry over a lost job.

---

## Error Handling

| Failure point | Behavior |
|---|---|
| Scraper blocked / timeout | Log to Logs sheet, skip keyword, continue |
| LLM extraction fails | Log error, set Postings `status = failed`, skip job; retry on next run |
| Sheets API error | Raise — stop the run, log to console |
| Dedup check fails | Treat as non-duplicate (safe default) |
| CSV import bad row | Log warning, skip row, continue |

---

## Testing

- **Unit tests:** `dedup.py` (normalization edge cases), `aggregator.py` (frequency/priority logic) — pure functions, no mocks
- **Integration tests:** `sheets/client.py` — uses a separate test spreadsheet via `TEST_GOOGLE_SHEETS_ID` env var
- **Scraper tests:** Use saved HTML fixtures to avoid hitting live sites
- **LLM tests:** Use recorded response fixtures — no live API calls in CI

---

## Scraping Scope

- **Initial target:** MyCareersFuture only
- **Future:** JobStreet added as a second `BaseScraper` implementation; no other code changes required

---

## Success Criteria

1. Single run scrapes 50+ jobs without being blocked
2. Market_Trends correctly identifies the top 5 most "valuable" skills by frequency × market_weight
3. Deduplication catches the same job across MCF and JobStreet (once JobStreet is added)
