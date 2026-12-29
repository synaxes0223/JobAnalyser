# Job Analyser

A Python pipeline that collects job postings, uses an LLM to turn each description into structured skills data, and ranks which skills the market asks for most.

**Python · Anthropic / OpenAI / Groq · pandas · Google Sheets + Apps Script · pytest**

## The problem

Job descriptions are free text, so it is hard to see which skills really matter for a role. This tool reads them in bulk and answers a simple question: *what should I learn next?*

## How it works

```mermaid
flowchart LR
    A[MyCareersFuture API<br/>JobStreet · CSV / Excel] --> B[Deduplicate]
    B --> C[(Google Sheets<br/>Postings)]
    C --> D[LLM extraction<br/>skills + seniority as JSON]
    D --> E[Aggregate<br/>frequency + average salary]
    E --> F[LLM weighting<br/>1 to 10]
    F --> G[(Google Sheets<br/>Market_Trends)]
```

Each skill's priority score is its frequency multiplied by its market weight.

## Design decisions

- **Swappable LLM providers:** Anthropic, OpenAI and Groq sit behind one interface, so changing provider is a config setting.
- **Structured output:** the model must return JSON with fixed keys, which become typed objects before anything is saved.
- **One bad posting does not stop the run:** it is marked `failed` and the rest continue.
- **Progress is saved in batches:** an interrupted run keeps the work already done.
- **Works without an API key:** prompts can be exported to files, pasted into any chat model, and the answers imported back.
- **Google Sheets as the database:** results can be filtered and charted without building a UI.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # add your LLM key and Apps Script URL
python cli.py full            # scrape, extract, rank
```

The Google Sheet and Apps Script need a one-time setup. See the [setup guide](docs/SETUP.md).

## Tests

69 tests, with external services mocked.

```bash
pytest -q
```

## Limitations

- Market weights are an LLM's judgement, so treat the ranking as a guide and not a statistic.
- Extraction quality has not been measured against a labelled dataset.
- The Apps Script endpoint has no authentication of its own, so its URL must be kept private.
- The JobStreet scraper depends on page layout and may need updating. Check a site's terms before scraping it.
