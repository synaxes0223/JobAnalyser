# Job Analyser — setup and usage guide

A personal Python tool that scrapes job postings, extracts in-demand skills via LLM, and tracks market trends in a Google Sheet — all on a daily schedule.

## What it does

1. **Scrapes** job listings from MyCareersFuture (public API) or JobStreet (Scrapling)
2. **Extracts** hard skills, soft skills, and seniority level from each job description using an LLM (Anthropic or OpenAI)
3. **Aggregates** skill frequency and salary data across all postings
4. **Ranks** skills by a market-weight priority score and writes the results to Google Sheets
5. **Purges** postings older than 180 days automatically

The output is a live Google Sheet you can query, filter, and chart however you like.

## Architecture

```
Phase 1 (scrape)                Phase 2 (process)
─────────────────               ──────────────────────────────────
Config sheet                    Postings sheet (pending rows)
  │                               │
  ▼                               ▼
Scraper factory             LLM provider (Anthropic / OpenAI)
  │                               │
  ▼                               ▼
Postings sheet ────────── Skills_Breakdown sheet
                                  │
                                  ▼
                           Market_Trends sheet
```

Data lives entirely in Google Sheets, accessed via a Google Apps Script web app (no credentials file required).

## Google Sheets structure

| Sheet | Purpose |
|---|---|
| `Postings` | Raw scraped job listings |
| `Skills_Breakdown` | Per-job extracted skills |
| `Market_Trends` | Aggregated skill rankings with priority score |
| `Logs` | Pipeline run history |
| `Config` | Keywords and sources to scrape |

### Config sheet columns

| Column | Example | Notes |
|---|---|---|
| `keyword` | `AI Engineer` | Search term passed to the scraper |
| `source` | `mycareersfuture` | `mycareersfuture`, `mycareersfuture_scraping`, or `jobstreet` |
| `status` | `active` | Only `active` rows are scraped |
| `source_url` | _(optional)_ | Unused; reserved for manual imports |
| `ai_prompt_version` | `v1` | For tracking prompt changes over time |

## Setup

### 1. Clone and install dependencies

```bash
git clone https://github.com/synaxes0223/JobAnalyser.git
cd JobAnalyser
pip install -r requirements.txt
```

### 2. Set up Google Apps Script

1. Open your Google Sheet and go to **Extensions → Apps Script**
2. Paste the contents of `apps_script/Code.gs` into the editor
3. Click **Deploy → New deployment**, choose **Web app**
   - Execute as: **Me**
   - Who has access: **Anyone**
4. Copy the `/exec` URL

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your values:

```env
LLM_PROVIDER=anthropic          # or openai
ANTHROPIC_API_KEY=your_key_here
OPENAI_API_KEY=your_key_here
APPS_SCRIPT_URL=https://script.google.com/macros/s/YOUR_DEPLOYMENT_ID/exec
```

### 4. Populate the Config sheet

Add rows to the `Config` sheet in your Google Spreadsheet:

| keyword | source | status | source_url | ai_prompt_version |
|---|---|---|---|---|
| AI Engineer | mycareersfuture | active | | v1 |
| Data Scientist | mycareersfuture | active | | v1 |
| Software Engineer | jobstreet | active | | v1 |

## Usage

```bash
# Scrape new job postings into the Postings sheet
python cli.py scrape

# Run LLM extraction on pending postings and update Market_Trends
python cli.py process

# Run the full pipeline (scrape + process)
python cli.py full

# Import jobs from a CSV or Excel file
python cli.py import jobs.csv

# Export pending jobs as prompt files (no API key needed)
python cli.py export-prompt

# Import the LLM response back into Sheets
python cli.py import-analysis exports/response_1.md
```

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

## Automate with Windows Task Scheduler

Run `python cli.py full` daily:

1. Open **Task Scheduler** → **Create Basic Task**
2. Set trigger: **Daily** at your preferred time
3. Action: **Start a program**
   - Program: `C:\path\to\python.exe`
   - Arguments: `cli.py full`
   - Start in: `C:\path\to\job-analyser`

## Supported scrapers

| Source key | Method | Notes |
|---|---|---|
| `mycareersfuture` | MCF public API | Fast, no browser required |
| `mycareersfuture_scraping` | Scrapling (headless browser) | Fallback option |
| `jobstreet` | Scrapling (headless browser) | CSS selectors may need tuning |

## Running tests

```bash
pytest tests/ -v
```

69 tests, all passing.

## Tech stack

- **Scraping:** [Scrapling](https://github.com/D4Vinci/Scrapling), `requests`
- **LLM:** Anthropic (`claude-3-5-sonnet`) or OpenAI (`gpt-4o`)
- **Storage:** Google Sheets via Apps Script web app
- **Data:** pandas
- **Tests:** pytest + unittest.mock
