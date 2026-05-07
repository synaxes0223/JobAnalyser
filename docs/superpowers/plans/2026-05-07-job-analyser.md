# Job Analyser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a modular Python tool that scrapes job postings from MyCareersFuture, extracts skills via a configurable LLM, stores results in Google Sheets, and runs daily via Task Scheduler.

**Architecture:** Two-phase pipeline — Phase 1 scrapes and persists raw postings; Phase 2 runs LLM extraction per job then a batch market-weight call, updates Market_Trends, and purges old rows. Each phase runs independently via CLI.

**Tech Stack:** Python 3.10+, Scrapling (DynamicFetcher), gspread + pandas, Anthropic/OpenAI SDK, python-dotenv, pytest

---

## File Map

```
job_analyser/
├── __init__.py
├── models.py                          # JobPosting, SkillsResult, WeightedSkill dataclasses
├── config.py                          # Env var loader → Config dataclass
├── dedup.py                           # normalize(), make_job_id(), is_duplicate()
├── importer.py                        # import_from_file() CSV/Excel → list[JobPosting]
├── processor.py                       # Processor: per-job LLM extraction + sheet writes
├── aggregator.py                      # aggregate_skills(), build_market_trends()
├── pipeline.py                        # run_phase1(), run_phase2(), run_full()
├── scraper/
│   ├── __init__.py
│   ├── base.py                        # Abstract BaseScraper
│   └── mycareersfuture.py             # MCFScraper(BaseScraper)
├── ai/
│   ├── __init__.py
│   ├── base.py                        # Abstract LLMProvider
│   ├── anthropic_provider.py          # AnthropicProvider
│   ├── openai_provider.py             # OpenAIProvider
│   └── factory.py                     # create_provider(config) → LLMProvider
└── sheets/
    ├── __init__.py
    ├── schema.py                      # Column name lists per sheet
    └── client.py                      # SheetsClient wrapping gspread
cli.py                                 # argparse CLI: scrape / process / import / full
tests/
├── __init__.py
├── test_dedup.py
├── test_aggregator.py
├── test_importer.py
├── test_mycareersfuture.py
├── test_processor.py
└── test_pipeline.py
requirements.txt
.env.example
pytest.ini
```

---

## Task 1: Project Scaffolding

**Files:**
- Create: all `__init__.py` files, `requirements.txt`, `.env.example`, `pytest.ini`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p job_analyser/scraper job_analyser/ai job_analyser/sheets tests
touch job_analyser/__init__.py job_analyser/scraper/__init__.py
touch job_analyser/ai/__init__.py job_analyser/sheets/__init__.py
touch tests/__init__.py
```

- [ ] **Step 2: Write `requirements.txt`**

```
scrapling>=0.2.9
gspread>=6.1.0
google-auth>=2.29.0
pandas>=2.2.0
anthropic>=0.28.0
openai>=1.30.0
python-dotenv>=1.0.1
openpyxl>=3.1.2
pytest>=8.2.0
pytest-mock>=3.14.0
```

- [ ] **Step 3: Write `.env.example`**

```
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=your_key_here
OPENAI_API_KEY=your_key_here
GOOGLE_SHEETS_ID=your_spreadsheet_id_here
GOOGLE_CREDENTIALS_PATH=credentials.json
TEST_GOOGLE_SHEETS_ID=your_test_spreadsheet_id_here
```

- [ ] **Step 4: Write `pytest.ini`**

```ini
[pytest]
testpaths = tests
python_files = test_*.py
```

- [ ] **Step 5: Install dependencies**

```bash
pip install -r requirements.txt
playwright install chromium
```

Expected: no errors.

- [ ] **Step 6: Commit**

```bash
git init
git add .
git commit -m "chore: initial project scaffolding"
```

---

## Task 2: Data Models

**Files:**
- Create: `job_analyser/models.py`

- [ ] **Step 1: Write `job_analyser/models.py`**

```python
from dataclasses import dataclass, field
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
```

- [ ] **Step 2: Verify models import cleanly**

```bash
python -c "from job_analyser.models import JobPosting, SkillsResult, WeightedSkill; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add job_analyser/models.py
git commit -m "feat: add data models"
```

---

## Task 3: Config Module

**Files:**
- Create: `job_analyser/config.py`

- [ ] **Step 1: Write `job_analyser/config.py`**

```python
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    llm_provider: str
    anthropic_api_key: str
    openai_api_key: str
    google_sheets_id: str
    google_credentials_path: str


def load_config() -> Config:
    return Config(
        llm_provider=os.getenv("LLM_PROVIDER", "anthropic"),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        google_sheets_id=os.getenv("GOOGLE_SHEETS_ID", ""),
        google_credentials_path=os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json"),
    )
```

- [ ] **Step 2: Verify config loads**

```bash
python -c "from job_analyser.config import load_config; c = load_config(); print(c.llm_provider)"
```

Expected: `anthropic` (or whatever is in your `.env`)

- [ ] **Step 3: Commit**

```bash
git add job_analyser/config.py
git commit -m "feat: add config loader"
```

---

## Task 4: Deduplication Logic

**Files:**
- Create: `job_analyser/dedup.py`, `tests/test_dedup.py`

- [ ] **Step 1: Write the failing tests in `tests/test_dedup.py`**

```python
import pandas as pd
import pytest
from job_analyser.dedup import normalize, make_job_id, is_duplicate


def test_normalize_lowercase():
    assert normalize("OpenAI") == "openai"


def test_normalize_strips_pte_ltd():
    result = normalize("Acme Pte. Ltd.")
    assert "pte" not in result
    assert "ltd" not in result
    assert "acme" in result


def test_normalize_strips_special_chars():
    assert normalize("Foo & Bar!") == "foo  bar"


def test_make_job_id_is_deterministic():
    assert make_job_id("AI Engineer", "OpenAI") == make_job_id("AI Engineer", "OpenAI")


def test_make_job_id_cross_platform_dedup():
    # Same company, different formatting → same job_id
    assert make_job_id("AI Engineer", "OpenAI Pte. Ltd.") == make_job_id("AI Engineer", "openai")


def test_is_duplicate_detects_match():
    df = pd.DataFrame({"job_id": [make_job_id("AI Engineer", "OpenAI")]})
    assert is_duplicate("AI Engineer", "OpenAI", df) is True


def test_is_duplicate_no_match():
    df = pd.DataFrame({"job_id": [make_job_id("Data Scientist", "Google")]})
    assert is_duplicate("AI Engineer", "OpenAI", df) is False


def test_is_duplicate_empty_dataframe():
    assert is_duplicate("AI Engineer", "OpenAI", pd.DataFrame()) is False
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_dedup.py -v
```

Expected: `ModuleNotFoundError` or `ImportError` — module doesn't exist yet.

- [ ] **Step 3: Write `job_analyser/dedup.py`**

```python
import hashlib
import re
import pandas as pd

_STRIP_SUFFIXES = re.compile(
    r"\b(pte\.?\s*ltd\.?|sdn\.?\s*bhd\.?|inc\.?|corp\.?|llc\.?|co\.?)\b",
    re.IGNORECASE,
)
_NON_ALPHA = re.compile(r"[^a-z0-9\s]")


def normalize(text: str) -> str:
    text = text.lower()
    text = _STRIP_SUFFIXES.sub("", text)
    text = _NON_ALPHA.sub("", text)
    return text.strip()


def make_job_id(title: str, company: str) -> str:
    key = normalize(title) + normalize(company)
    return hashlib.sha256(key.encode()).hexdigest()


def is_duplicate(title: str, company: str, existing_df: pd.DataFrame) -> bool:
    if existing_df.empty or "job_id" not in existing_df.columns:
        return False
    job_id = make_job_id(title, company)
    return job_id in existing_df["job_id"].values
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
pytest tests/test_dedup.py -v
```

Expected: 8 passed.

- [ ] **Step 5: Commit**

```bash
git add job_analyser/dedup.py tests/test_dedup.py
git commit -m "feat: add deduplication logic"
```

---

## Task 5: Google Sheets Schema + Client

**Files:**
- Create: `job_analyser/sheets/schema.py`, `job_analyser/sheets/client.py`

- [ ] **Step 1: Write `job_analyser/sheets/schema.py`**

```python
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
CONFIG_COLS = ["keyword", "source_url", "ai_prompt_version", "status"]
```

- [ ] **Step 2: Write `job_analyser/sheets/client.py`**

```python
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class SheetsClient:
    def __init__(self, credentials_path: str, spreadsheet_id: str) -> None:
        creds = Credentials.from_service_account_file(credentials_path, scopes=SCOPES)
        gc = gspread.authorize(creds)
        self._spreadsheet = gc.open_by_key(spreadsheet_id)

    def read_sheet(self, name: str) -> pd.DataFrame:
        ws = self._spreadsheet.worksheet(name)
        records = ws.get_all_records()
        return pd.DataFrame(records)

    def append_rows(self, name: str, rows: list[list[Any]]) -> None:
        ws = self._spreadsheet.worksheet(name)
        ws.append_rows(rows, value_input_option="USER_ENTERED")

    def overwrite_sheet(self, name: str, headers: list[str], rows: list[list[Any]]) -> None:
        ws = self._spreadsheet.worksheet(name)
        ws.clear()
        ws.append_row(headers)
        if rows:
            ws.append_rows(rows, value_input_option="USER_ENTERED")

    def update_cell_by_job_id(
        self, sheet_name: str, job_id: str, col_name: str, value: str
    ) -> None:
        ws = self._spreadsheet.worksheet(sheet_name)
        df = pd.DataFrame(ws.get_all_records())
        if df.empty or "job_id" not in df.columns:
            return
        matches = df.index[df["job_id"] == job_id].tolist()
        if not matches:
            return
        col_idx = df.columns.tolist().index(col_name) + 1  # 1-indexed
        ws.update_cell(matches[0] + 2, col_idx, value)  # +2: 1-indexed + header

    def purge_old_rows(
        self, sheet_name: str, date_col: str, cutoff_days: int = 180
    ) -> list[str]:
        """Delete rows older than cutoff_days. Returns list of deleted job_ids."""
        ws = self._spreadsheet.worksheet(sheet_name)
        df = pd.DataFrame(ws.get_all_records())
        if df.empty or date_col not in df.columns:
            return []
        cutoff = date.today() - timedelta(days=cutoff_days)
        df[date_col] = pd.to_datetime(df[date_col]).dt.date
        old_mask = df[date_col] < cutoff
        purged_ids = (
            df[old_mask]["job_id"].tolist() if "job_id" in df.columns else []
        )
        for idx in reversed(df[old_mask].index.tolist()):
            ws.delete_rows(idx + 2)
        return purged_ids

    def delete_rows_by_job_ids(self, sheet_name: str, job_ids: list[str]) -> int:
        """Delete all rows in sheet_name where job_id is in job_ids."""
        if not job_ids:
            return 0
        ws = self._spreadsheet.worksheet(sheet_name)
        df = pd.DataFrame(ws.get_all_records())
        if df.empty or "job_id" not in df.columns:
            return 0
        to_delete = df[df["job_id"].isin(job_ids)].index.tolist()
        for idx in reversed(to_delete):
            ws.delete_rows(idx + 2)
        return len(to_delete)
```

- [ ] **Step 3: Verify the Google Sheets integration manually**

Before running, ensure:
1. A Google Cloud service account JSON key is saved as `credentials.json` in project root.
2. A Google Spreadsheet exists with tabs: `Postings`, `Skills_Breakdown`, `Market_Trends`, `Logs`, `Config`.
3. The spreadsheet is shared with the service account email (edit access).
4. `GOOGLE_SHEETS_ID` and `TEST_GOOGLE_SHEETS_ID` are set in `.env`.

```bash
python -c "
from job_analyser.sheets.client import SheetsClient
from job_analyser.config import load_config
import os; from dotenv import load_dotenv; load_dotenv()
c = load_config()
s = SheetsClient(c.google_credentials_path, c.google_sheets_id)
print(s.read_sheet('Config'))
"
```

Expected: prints DataFrame (empty is fine if Config sheet has no rows).

- [ ] **Step 4: Commit**

```bash
git add job_analyser/sheets/
git commit -m "feat: add Google Sheets schema and client"
```

---

## Task 6: LLM Provider — Base + Anthropic

**Files:**
- Create: `job_analyser/ai/base.py`, `job_analyser/ai/anthropic_provider.py`, `tests/fixtures/llm_skills_response.json`, `tests/fixtures/llm_weights_response.json`

- [ ] **Step 1: Create fixture files**

`tests/fixtures/llm_skills_response.json`:
```json
{
  "hard_skills": ["Python", "PyTorch", "LangChain"],
  "soft_skills": ["Stakeholder Management", "Communication"],
  "seniority_level": "Senior"
}
```

`tests/fixtures/llm_weights_response.json`:
```json
[
  {"skill_name": "Python", "market_weight": 9},
  {"skill_name": "PyTorch", "market_weight": 8}
]
```

- [ ] **Step 2: Write `job_analyser/ai/base.py`**

```python
from abc import ABC, abstractmethod
from job_analyser.models import SkillsResult, WeightedSkill


class LLMProvider(ABC):
    @abstractmethod
    def extract_skills(self, title: str, description: str) -> SkillsResult:
        ...

    @abstractmethod
    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]:
        ...
```

- [ ] **Step 3: Write `job_analyser/ai/anthropic_provider.py`**

```python
import json
import anthropic
from job_analyser.ai.base import LLMProvider
from job_analyser.models import SkillsResult, WeightedSkill

_EXTRACT_SYSTEM = "You are a JSON-only responder. Return only valid JSON with no explanation."

_EXTRACT_PROMPT = """\
Given this job title and description, return a JSON object with keys:
- hard_skills: list of strings (technical skills, e.g. Python, PyTorch)
- soft_skills: list of strings (e.g. Stakeholder Management)
- seniority_level: exactly one of: Junior, Mid, Senior, Lead

Job Title: {title}
Job Description: {description}"""

_WEIGHT_SYSTEM = "You are a JSON-only responder. Return only valid JSON with no explanation."

_WEIGHT_PROMPT = """\
Given this table of skills with frequency and average salary data, assign a market_weight \
integer from 1 to 10 to each skill. A weight of 10 means the skill appears most often in \
senior or high-salary roles. Return a JSON array where each object has skill_name and market_weight.

Skills data:
{skills_json}"""


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022") -> None:
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def extract_skills(self, title: str, description: str) -> SkillsResult:
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            system=_EXTRACT_SYSTEM,
            messages=[
                {
                    "role": "user",
                    "content": _EXTRACT_PROMPT.format(title=title, description=description),
                }
            ],
        )
        data = json.loads(msg.content[0].text)
        return SkillsResult(
            hard_skills=data.get("hard_skills", []),
            soft_skills=data.get("soft_skills", []),
            seniority_level=data.get("seniority_level", "Mid"),
        )

    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]:
        skills_json = json.dumps(aggregated, indent=2)
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=_WEIGHT_SYSTEM,
            messages=[
                {
                    "role": "user",
                    "content": _WEIGHT_PROMPT.format(skills_json=skills_json),
                }
            ],
        )
        items = json.loads(msg.content[0].text)
        weight_map = {item["skill_name"]: item["market_weight"] for item in items}
        return [
            WeightedSkill(
                skill_name=row["skill_name"],
                skill_type=row["skill_type"],
                frequency=row["frequency"],
                avg_salary=row["avg_salary"],
                market_weight=weight_map.get(row["skill_name"], 5),
                priority_score=float(row["frequency"] * weight_map.get(row["skill_name"], 5)),
            )
            for row in aggregated
        ]
```

- [ ] **Step 4: Write tests using fixtures**

Create `tests/test_anthropic_provider.py`:

```python
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from job_analyser.ai.anthropic_provider import AnthropicProvider
from job_analyser.models import SkillsResult, WeightedSkill

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def _make_message(text: str):
    msg = MagicMock()
    msg.content = [MagicMock(text=text)]
    return msg


def test_extract_skills_parses_response():
    raw = (FIXTURE_DIR / "llm_skills_response.json").read_text()
    with patch("job_analyser.ai.anthropic_provider.anthropic.Anthropic") as MockClient:
        MockClient.return_value.messages.create.return_value = _make_message(raw)
        provider = AnthropicProvider(api_key="test")
        result = provider.extract_skills("AI Engineer", "Build LLM systems")

    assert isinstance(result, SkillsResult)
    assert "Python" in result.hard_skills
    assert result.seniority_level == "Senior"


def test_assign_market_weights_returns_weighted_skills():
    raw = (FIXTURE_DIR / "llm_weights_response.json").read_text()
    aggregated = [
        {"skill_name": "Python", "skill_type": "hard", "frequency": 10, "avg_salary": "SGD 8,000"},
        {"skill_name": "PyTorch", "skill_type": "hard", "frequency": 5, "avg_salary": "N/A"},
    ]
    with patch("job_analyser.ai.anthropic_provider.anthropic.Anthropic") as MockClient:
        MockClient.return_value.messages.create.return_value = _make_message(raw)
        provider = AnthropicProvider(api_key="test")
        result = provider.assign_market_weights(aggregated)

    assert len(result) == 2
    python_skill = next(s for s in result if s.skill_name == "Python")
    assert python_skill.market_weight == 9
    assert python_skill.priority_score == 90.0
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/test_anthropic_provider.py -v
```

Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add job_analyser/ai/base.py job_analyser/ai/anthropic_provider.py tests/
git commit -m "feat: add LLM provider base and Anthropic implementation"
```

---

## Task 7: OpenAI Provider + Factory

**Files:**
- Create: `job_analyser/ai/openai_provider.py`, `job_analyser/ai/factory.py`, `tests/test_openai_provider.py`

- [ ] **Step 1: Write the failing test in `tests/test_openai_provider.py`**

```python
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from job_analyser.ai.openai_provider import OpenAIProvider
from job_analyser.models import SkillsResult

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def _make_completion(text: str):
    completion = MagicMock()
    completion.choices = [MagicMock(message=MagicMock(content=text))]
    return completion


def test_extract_skills_parses_response():
    raw = (FIXTURE_DIR / "llm_skills_response.json").read_text()
    with patch("job_analyser.ai.openai_provider.OpenAI") as MockClient:
        MockClient.return_value.chat.completions.create.return_value = _make_completion(raw)
        provider = OpenAIProvider(api_key="test")
        result = provider.extract_skills("AI Engineer", "Build LLM systems")

    assert isinstance(result, SkillsResult)
    assert "Python" in result.hard_skills
    assert result.seniority_level == "Senior"
```

- [ ] **Step 2: Run test to confirm it fails**

```bash
pytest tests/test_openai_provider.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Write `job_analyser/ai/openai_provider.py`**

```python
import json
from openai import OpenAI
from job_analyser.ai.base import LLMProvider
from job_analyser.models import SkillsResult, WeightedSkill

_EXTRACT_PROMPT = """\
Given this job title and description, return a JSON object with keys:
- hard_skills: list of strings (technical skills, e.g. Python, PyTorch)
- soft_skills: list of strings (e.g. Stakeholder Management)
- seniority_level: exactly one of: Junior, Mid, Senior, Lead

Job Title: {title}
Job Description: {description}"""

_WEIGHT_PROMPT = """\
Given this table of skills with frequency and average salary data, assign a market_weight \
integer from 1 to 10 to each skill. A weight of 10 means the skill appears most often in \
senior or high-salary roles. Return a JSON object with key "skills" containing an array \
where each element has skill_name and market_weight.

Skills data:
{skills_json}"""


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "gpt-4o") -> None:
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def extract_skills(self, title: str, description: str) -> SkillsResult:
        resp = self._client.chat.completions.create(
            model=self._model,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "user",
                    "content": _EXTRACT_PROMPT.format(title=title, description=description),
                }
            ],
        )
        data = json.loads(resp.choices[0].message.content)
        return SkillsResult(
            hard_skills=data.get("hard_skills", []),
            soft_skills=data.get("soft_skills", []),
            seniority_level=data.get("seniority_level", "Mid"),
        )

    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]:
        skills_json = json.dumps(aggregated, indent=2)
        resp = self._client.chat.completions.create(
            model=self._model,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "user",
                    "content": _WEIGHT_PROMPT.format(skills_json=skills_json),
                }
            ],
        )
        raw = json.loads(resp.choices[0].message.content)
        items = raw.get("skills", [])
        weight_map = {item["skill_name"]: item["market_weight"] for item in items}
        return [
            WeightedSkill(
                skill_name=row["skill_name"],
                skill_type=row["skill_type"],
                frequency=row["frequency"],
                avg_salary=row["avg_salary"],
                market_weight=weight_map.get(row["skill_name"], 5),
                priority_score=float(row["frequency"] * weight_map.get(row["skill_name"], 5)),
            )
            for row in aggregated
        ]
```

- [ ] **Step 4: Write `job_analyser/ai/factory.py`**

```python
from job_analyser.ai.base import LLMProvider
from job_analyser.ai.anthropic_provider import AnthropicProvider
from job_analyser.ai.openai_provider import OpenAIProvider
from job_analyser.config import Config


def create_provider(config: Config) -> LLMProvider:
    if config.llm_provider == "openai":
        return OpenAIProvider(api_key=config.openai_api_key)
    return AnthropicProvider(api_key=config.anthropic_api_key)
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/test_openai_provider.py -v
```

Expected: 1 passed.

- [ ] **Step 6: Commit**

```bash
git add job_analyser/ai/openai_provider.py job_analyser/ai/factory.py tests/test_openai_provider.py
git commit -m "feat: add OpenAI provider and LLM factory"
```

---

## Task 8: MCF Scraper

**Files:**
- Create: `job_analyser/scraper/base.py`, `job_analyser/scraper/mycareersfuture.py`, `tests/test_mycareersfuture.py`

- [ ] **Step 1: Write the failing tests in `tests/test_mycareersfuture.py`**

```python
from unittest.mock import MagicMock, patch, call
from job_analyser.scraper.mycareersfuture import MCFScraper


def _make_card(title="AI Engineer", company="TechCorp Pte. Ltd.",
               salary="SGD 6,000 - 10,000", href="/job/12345"):
    card = MagicMock()

    def css_first(sel):
        mapping = {
            "[data-testid='job-title']": MagicMock(text=title),
            "[data-testid='company-name']": MagicMock(text=company),
            "[data-testid='salary']": MagicMock(text=salary) if salary else None,
            "a": MagicMock(attrib={"href": href}),
        }
        return mapping.get(sel)

    card.css_first.side_effect = css_first
    return card


def _make_detail_page(description="We are looking for an AI Engineer with Python skills."):
    page = MagicMock()
    page.css_first.return_value = MagicMock(text=description)
    return page


def test_scrape_returns_job_postings():
    listing_page = MagicMock()
    listing_page.css.return_value = [_make_card()]
    detail_page = _make_detail_page()

    with patch("job_analyser.scraper.mycareersfuture.DynamicFetcher") as MockFetcher:
        instance = MockFetcher.return_value
        instance.fetch.side_effect = [listing_page, detail_page]
        scraper = MCFScraper()
        result = scraper.scrape("AI Engineer")

    assert len(result) == 1
    assert result[0].title == "AI Engineer"
    assert result[0].company == "TechCorp Pte. Ltd."
    assert result[0].salary_range == "SGD 6,000 - 10,000"
    assert "Python" in result[0].description


def test_scrape_uses_na_when_salary_missing():
    listing_page = MagicMock()
    listing_page.css.return_value = [_make_card(salary=None)]
    detail_page = _make_detail_page()

    with patch("job_analyser.scraper.mycareersfuture.DynamicFetcher") as MockFetcher:
        instance = MockFetcher.return_value
        instance.fetch.side_effect = [listing_page, detail_page]
        scraper = MCFScraper()
        result = scraper.scrape("AI Engineer")

    assert result[0].salary_range == "N/A"


def test_scrape_skips_card_with_missing_title():
    bad_card = MagicMock()
    bad_card.css_first.side_effect = Exception("element not found")
    listing_page = MagicMock()
    listing_page.css.return_value = [bad_card]

    with patch("job_analyser.scraper.mycareersfuture.DynamicFetcher") as MockFetcher:
        instance = MockFetcher.return_value
        instance.fetch.return_value = listing_page
        scraper = MCFScraper()
        result = scraper.scrape("AI Engineer")

    assert result == []
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_mycareersfuture.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Write `job_analyser/scraper/base.py`**

```python
from abc import ABC, abstractmethod
from job_analyser.models import JobPosting


class BaseScraper(ABC):
    @abstractmethod
    def scrape(self, keyword: str) -> list[JobPosting]:
        ...
```

- [ ] **Step 4: Write `job_analyser/scraper/mycareersfuture.py`**

```python
import time
from datetime import date

# Requires: pip install scrapling && playwright install chromium
from scrapling.fetchers import DynamicFetcher  # verify import against installed scrapling version

from job_analyser.scraper.base import BaseScraper
from job_analyser.models import JobPosting
from job_analyser.dedup import make_job_id

_BASE_URL = "https://www.mycareersfuture.gov.sg"
_SEARCH_URL = _BASE_URL + "/search?search={keyword}&sortBy=new_posting_date"
_REQUEST_DELAY = 1.5  # seconds between detail page fetches


class MCFScraper(BaseScraper):
    def __init__(self, max_pages: int = 5) -> None:
        self._max_pages = max_pages
        self._fetcher = DynamicFetcher()

    def scrape(self, keyword: str) -> list[JobPosting]:
        postings: list[JobPosting] = []
        url = _SEARCH_URL.format(keyword=keyword.replace(" ", "+"))
        listing_page = self._fetcher.fetch(url, headless=True, network_idle=True)
        cards = listing_page.css("[data-testid='job-card']")

        for card in cards:
            try:
                title = card.css_first("[data-testid='job-title']").text.strip()
                company = card.css_first("[data-testid='company-name']").text.strip()
                salary_el = card.css_first("[data-testid='salary']")
                salary_range = salary_el.text.strip() if salary_el else "N/A"
                link = card.css_first("a")
                source_url = _BASE_URL + link.attrib["href"] if link else ""

                time.sleep(_REQUEST_DELAY)
                detail = self._fetcher.fetch(source_url, headless=True, network_idle=True)
                desc_el = detail.css_first("[data-testid='job-description']")
                description = desc_el.text.strip() if desc_el else ""

                postings.append(
                    JobPosting(
                        job_id=make_job_id(title, company),
                        source_url=source_url,
                        title=title,
                        company=company,
                        salary_range=salary_range,
                        description=description,
                        date_scraped=date.today(),
                    )
                )
            except Exception:
                continue

        return postings
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/test_mycareersfuture.py -v
```

Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add job_analyser/scraper/ tests/test_mycareersfuture.py
git commit -m "feat: add BaseScraper and MCFScraper"
```

---

## Task 9: Aggregator

**Files:**
- Create: `job_analyser/aggregator.py`, `tests/test_aggregator.py`

- [ ] **Step 1: Write the failing tests in `tests/test_aggregator.py`**

```python
import pandas as pd
import pytest
from unittest.mock import MagicMock
from job_analyser.aggregator import aggregate_skills, build_market_trends, _parse_salary_midpoint
from job_analyser.models import WeightedSkill


def test_parse_salary_midpoint_range():
    assert _parse_salary_midpoint("SGD 5,000 - 8,000") == pytest.approx(6500.0)


def test_parse_salary_midpoint_single_number():
    assert _parse_salary_midpoint("SGD 6,000") == pytest.approx(6000.0)


def test_parse_salary_midpoint_na():
    assert _parse_salary_midpoint("N/A") is None


def test_parse_salary_midpoint_empty():
    assert _parse_salary_midpoint("") is None


def test_aggregate_skills_counts_frequency():
    skills_df = pd.DataFrame([
        {"job_id": "a", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Senior"},
        {"job_id": "b", "skill_name": "Python", "skill_type": "hard", "seniority_level": "Mid"},
        {"job_id": "c", "skill_name": "SQL", "skill_type": "hard", "seniority_level": "Junior"},
    ])
    postings_df = pd.DataFrame([
        {"job_id": "a", "salary_range": "SGD 8,000 - 12,000"},
        {"job_id": "b", "salary_range": "SGD 6,000 - 8,000"},
        {"job_id": "c", "salary_range": "N/A"},
    ])
    result = aggregate_skills(skills_df, postings_df)
    python_row = next(r for r in result if r["skill_name"] == "Python")
    assert python_row["frequency"] == 2
    assert python_row["avg_salary"] == "SGD 8,500"


def test_aggregate_skills_na_when_insufficient_salary_data():
    skills_df = pd.DataFrame([
        {"job_id": "a", "skill_name": "SQL", "skill_type": "hard", "seniority_level": "Junior"},
    ])
    postings_df = pd.DataFrame([{"job_id": "a", "salary_range": "N/A"}])
    result = aggregate_skills(skills_df, postings_df)
    assert result[0]["avg_salary"] == "N/A"


def test_aggregate_skills_empty():
    assert aggregate_skills(pd.DataFrame(), pd.DataFrame()) == []


def test_build_market_trends_delegates_to_llm():
    mock_llm = MagicMock()
    mock_llm.assign_market_weights.return_value = [
        WeightedSkill("Python", "hard", 2, "SGD 8,500", 9, 18.0)
    ]
    aggregated = [
        {"skill_name": "Python", "skill_type": "hard", "frequency": 2, "avg_salary": "SGD 8,500"}
    ]
    result = build_market_trends(aggregated, mock_llm)
    assert result[0].market_weight == 9
    mock_llm.assign_market_weights.assert_called_once_with(aggregated)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_aggregator.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Write `job_analyser/aggregator.py`**

```python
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
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_aggregator.py -v
```

Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add job_analyser/aggregator.py tests/test_aggregator.py
git commit -m "feat: add skill aggregator"
```

---

## Task 10: Processor

**Files:**
- Create: `job_analyser/processor.py`, `tests/test_processor.py`

- [ ] **Step 1: Write the failing tests in `tests/test_processor.py`**

```python
from unittest.mock import MagicMock, call
from datetime import date
from job_analyser.processor import Processor
from job_analyser.models import JobPosting, SkillsResult


def _make_posting(job_id="abc123", title="AI Engineer", description="Build AI"):
    return JobPosting(
        job_id=job_id,
        source_url="https://example.com",
        title=title,
        company="TechCorp",
        salary_range="N/A",
        description=description,
        date_scraped=date.today(),
    )


def test_process_job_writes_skills_to_sheet():
    mock_llm = MagicMock()
    mock_llm.extract_skills.return_value = SkillsResult(
        hard_skills=["Python", "PyTorch"],
        soft_skills=["Communication"],
        seniority_level="Senior",
    )
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)
    posting = _make_posting()

    processor.process_pending([posting])

    mock_sheets.append_rows.assert_called_once()
    rows = mock_sheets.append_rows.call_args[0][1]
    skill_names = [r[1] for r in rows]
    assert "Python" in skill_names
    assert "Communication" in skill_names


def test_process_job_marks_status_processed():
    mock_llm = MagicMock()
    mock_llm.extract_skills.return_value = SkillsResult(["Python"], [], "Mid")
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)
    posting = _make_posting()

    processor.process_pending([posting])

    mock_sheets.update_cell_by_job_id.assert_called_with(
        "Postings", "abc123", "status", "processed"
    )


def test_process_job_marks_failed_on_llm_error():
    mock_llm = MagicMock()
    mock_llm.extract_skills.side_effect = Exception("API error")
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)
    posting = _make_posting()

    count = processor.process_pending([posting])

    assert count == 0
    mock_sheets.update_cell_by_job_id.assert_called_with(
        "Postings", "abc123", "status", "failed"
    )


def test_process_pending_returns_processed_count():
    mock_llm = MagicMock()
    mock_llm.extract_skills.return_value = SkillsResult(["Python"], [], "Mid")
    mock_sheets = MagicMock()
    processor = Processor(mock_llm, mock_sheets)

    count = processor.process_pending([_make_posting("id1"), _make_posting("id2")])

    assert count == 2
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_processor.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Write `job_analyser/processor.py`**

```python
from __future__ import annotations

import logging

from job_analyser.ai.base import LLMProvider
from job_analyser.models import JobPosting
from job_analyser.sheets.client import SheetsClient

logger = logging.getLogger(__name__)


class Processor:
    def __init__(self, llm: LLMProvider, sheets: SheetsClient) -> None:
        self._llm = llm
        self._sheets = sheets

    def process_pending(self, postings: list[JobPosting]) -> int:
        processed = 0
        for posting in postings:
            try:
                result = self._llm.extract_skills(posting.title, posting.description)
            except Exception as exc:
                logger.error("LLM extraction failed for %s: %s", posting.job_id, exc)
                self._sheets.update_cell_by_job_id(
                    "Postings", posting.job_id, "status", "failed"
                )
                continue

            rows = [
                [posting.job_id, skill, "hard", result.seniority_level]
                for skill in result.hard_skills
            ] + [
                [posting.job_id, skill, "soft", result.seniority_level]
                for skill in result.soft_skills
            ]

            if rows:
                self._sheets.append_rows("Skills_Breakdown", rows)

            self._sheets.update_cell_by_job_id(
                "Postings", posting.job_id, "status", "processed"
            )
            processed += 1

        return processed
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_processor.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add job_analyser/processor.py tests/test_processor.py
git commit -m "feat: add LLM processor"
```

---

## Task 11: CSV/Excel Importer

**Files:**
- Create: `job_analyser/importer.py`, `tests/test_importer.py`

- [ ] **Step 1: Write the failing tests in `tests/test_importer.py`**

```python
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_importer.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Write `job_analyser/importer.py`**

```python
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import pandas as pd

from job_analyser.dedup import make_job_id
from job_analyser.models import JobPosting

logger = logging.getLogger(__name__)


def import_from_file(path: str) -> list[JobPosting]:
    p = Path(path)
    if p.suffix == ".csv":
        df = pd.read_csv(path)
    elif p.suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    else:
        raise ValueError(f"Unsupported file type: {p.suffix}. Use .csv or .xlsx")

    postings: list[JobPosting] = []
    for idx, row in df.iterrows():
        title = str(row.get("title", "")).strip()
        company = str(row.get("company", "")).strip()
        if not title or not company:
            logger.warning("Skipping row %s: missing title or company", idx)
            continue
        postings.append(
            JobPosting(
                job_id=make_job_id(title, company),
                source_url=str(row.get("source_url", "")),
                title=title,
                company=company,
                salary_range=str(row.get("salary_range", "N/A")),
                description=str(row.get("description", "")),
                date_scraped=date.today(),
            )
        )
    return postings
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_importer.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add job_analyser/importer.py tests/test_importer.py
git commit -m "feat: add CSV/Excel importer"
```

---

## Task 12: Pipeline

**Files:**
- Create: `job_analyser/pipeline.py`, `tests/test_pipeline.py`

- [ ] **Step 1: Write the failing tests in `tests/test_pipeline.py`**

```python
from datetime import date
from unittest.mock import MagicMock, patch, call
import pandas as pd
from job_analyser.pipeline import run_phase1, run_phase2
from job_analyser.config import Config
from job_analyser.models import JobPosting, WeightedSkill


def _config():
    return Config(
        llm_provider="anthropic",
        anthropic_api_key="test",
        openai_api_key="",
        google_sheets_id="test-id",
        google_credentials_path="credentials.json",
    )


def _make_posting(job_id="abc", title="AI Engineer", company="Corp"):
    return JobPosting(
        job_id=job_id, source_url="", title=title, company=company,
        salary_range="N/A", description="desc", date_scraped=date.today(),
    )


def test_run_phase1_appends_new_jobs():
    mock_sheets = MagicMock()
    mock_sheets.read_sheet.side_effect = lambda name: (
        pd.DataFrame([{"keyword": "AI Engineer", "source_url": "", "ai_prompt_version": "v1", "status": "active"}])
        if name == "Config"
        else pd.DataFrame()
    )

    with patch("job_analyser.pipeline.MCFScraper") as MockScraper:
        MockScraper.return_value.scrape.return_value = [_make_posting()]
        result = run_phase1(_config(), mock_sheets)

    mock_sheets.append_rows.assert_any_call("Postings", [list(map(str, [
        "abc", "", "AI Engineer", "Corp", "N/A", "desc", str(date.today()), "pending"
    ]))])
    assert result["jobs_found"] == 1


def test_run_phase1_skips_duplicates():
    mock_sheets = MagicMock()
    existing_id = _make_posting().job_id
    mock_sheets.read_sheet.side_effect = lambda name: (
        pd.DataFrame([{"keyword": "AI Engineer", "source_url": "", "ai_prompt_version": "v1", "status": "active"}])
        if name == "Config"
        else pd.DataFrame([{"job_id": existing_id}])
    )

    with patch("job_analyser.pipeline.MCFScraper") as MockScraper:
        MockScraper.return_value.scrape.return_value = [_make_posting()]
        result = run_phase1(_config(), mock_sheets)

    assert result["jobs_found"] == 0


def test_run_phase1_logs_scraper_errors():
    mock_sheets = MagicMock()
    mock_sheets.read_sheet.side_effect = lambda name: (
        pd.DataFrame([{"keyword": "AI Engineer", "source_url": "", "ai_prompt_version": "v1", "status": "active"}])
        if name == "Config"
        else pd.DataFrame()
    )

    with patch("job_analyser.pipeline.MCFScraper") as MockScraper:
        MockScraper.return_value.scrape.side_effect = Exception("blocked")
        result = run_phase1(_config(), mock_sheets)

    assert result["jobs_found"] == 0
    assert len(result["errors"]) == 1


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
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_pipeline.py -v
```

Expected: `ImportError`

- [ ] **Step 3: Write `job_analyser/pipeline.py`**

```python
from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd

from job_analyser.ai.factory import create_provider
from job_analyser.config import Config, load_config
from job_analyser.dedup import is_duplicate
from job_analyser.models import JobPosting
from job_analyser.processor import Processor
from job_analyser.aggregator import aggregate_skills, build_market_trends
from job_analyser.scraper.mycareersfuture import MCFScraper
from job_analyser.sheets.client import SheetsClient
from job_analyser.sheets.schema import MARKET_TRENDS_COLS

logger = logging.getLogger(__name__)


def run_phase1(config: Config, sheets: SheetsClient) -> dict:
    config_df = sheets.read_sheet("Config")
    active = config_df[config_df["status"].str.lower() == "active"]
    existing_postings = sheets.read_sheet("Postings")
    scraper = MCFScraper()
    jobs_found = 0
    errors: list[str] = []

    for _, row in active.iterrows():
        keyword = row["keyword"]
        try:
            postings = scraper.scrape(keyword)
        except Exception as exc:
            msg = f"Scrape failed for keyword '{keyword}': {exc}"
            logger.error(msg)
            errors.append(msg)
            continue

        new_rows = []
        for p in postings:
            if not is_duplicate(p.title, p.company, existing_postings):
                new_rows.append([
                    p.job_id, p.source_url, p.title, p.company,
                    p.salary_range, p.description, str(p.date_scraped), p.status,
                ])
        if new_rows:
            sheets.append_rows("Postings", new_rows)
            jobs_found += len(new_rows)

    sheets.append_rows("Logs", [[
        datetime.now().isoformat(), "phase1", "completed",
        jobs_found, 0, "; ".join(errors) or "none",
    ]])
    return {"jobs_found": jobs_found, "errors": errors}


def run_phase2(config: Config, sheets: SheetsClient) -> dict:
    llm = create_provider(config)
    processor = Processor(llm, sheets)

    postings_df = sheets.read_sheet("Postings")
    pending_df = postings_df[postings_df["status"] == "pending"]

    pending_postings = [
        JobPosting(
            job_id=str(row["job_id"]),
            source_url=str(row["source_url"]),
            title=str(row["title"]),
            company=str(row["company"]),
            salary_range=str(row["salary_range"]),
            description=str(row["description"]),
            date_scraped=date.fromisoformat(str(row["date_scraped"])),
            status=str(row["status"]),
        )
        for _, row in pending_df.iterrows()
    ]

    processed = processor.process_pending(pending_postings)

    skills_df = sheets.read_sheet("Skills_Breakdown")
    all_postings_df = sheets.read_sheet("Postings")
    aggregated = aggregate_skills(skills_df, all_postings_df)

    if aggregated:
        weighted = build_market_trends(aggregated, llm)
        rows = sorted(
            [
                [w.skill_name, w.skill_type, w.frequency, w.avg_salary,
                 w.market_weight, w.priority_score]
                for w in weighted
            ],
            key=lambda r: r[5],  # priority_score descending → top skills first
            reverse=True,
        )
        sheets.overwrite_sheet("Market_Trends", MARKET_TRENDS_COLS, rows)

    purged_ids = sheets.purge_old_rows("Postings", "date_scraped")
    sheets.delete_rows_by_job_ids("Skills_Breakdown", purged_ids)

    sheets.append_rows("Logs", [[
        datetime.now().isoformat(), "phase2", "completed",
        0, processed, f"purged {len(purged_ids)} old jobs",
    ]])
    return {"processed": processed}


def run_full(config: Config | None = None) -> None:
    if config is None:
        config = load_config()
    sheets = SheetsClient(config.google_credentials_path, config.google_sheets_id)
    run_phase1(config, sheets)
    run_phase2(config, sheets)
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_pipeline.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Run full test suite**

```bash
pytest -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```bash
git add job_analyser/pipeline.py tests/test_pipeline.py
git commit -m "feat: add two-phase pipeline"
```

---

## Task 13: CLI

**Files:**
- Create: `cli.py`

- [ ] **Step 1: Write `cli.py`**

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

    args = parser.parse_args()

    from job_analyser.config import load_config
    from job_analyser.sheets.client import SheetsClient

    config = load_config()
    sheets = SheetsClient(config.google_credentials_path, config.google_sheets_id)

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


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify CLI help works**

```bash
python cli.py --help
python cli.py scrape --help
python cli.py import --help
```

Expected: help text printed, no errors.

- [ ] **Step 3: Run full test suite one final time**

```bash
pytest -v
```

Expected: all tests pass.

- [ ] **Step 4: Commit**

```bash
git add cli.py
git commit -m "feat: add CLI entrypoint"
```

---

## Task 14: Windows Task Scheduler Setup

**Files:** none (configuration only)

- [ ] **Step 1: Test full pipeline end-to-end manually**

```bash
python cli.py full
```

Verify in Google Sheets:
- Postings sheet has new rows with `status = pending` then `processed`
- Skills_Breakdown has rows linked by `job_id`
- Market_Trends has skills with `market_weight` and `priority_score`
- Logs sheet has two entries (phase1, phase2)

- [ ] **Step 2: Create Task Scheduler entry (Windows)**

Open Task Scheduler → Create Basic Task:
- Name: `Job Analyser Daily`
- Trigger: Daily at your preferred time (e.g. 08:00)
- Action: Start a program
  - Program: `python` (full path, e.g. `C:\Python310\python.exe`)
  - Arguments: `cli.py full`
  - Start in: `C:\Users\Asus\Desktop\source\job-analyser`

- [ ] **Step 3: Final commit**

```bash
git add .
git commit -m "chore: complete job analyser implementation"
```
