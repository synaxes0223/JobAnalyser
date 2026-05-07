Project: AI-Driven Job Market Trend Analyzer

1\. Project Overview

A personal tool to automate the collection and analysis of job postings to identify market trends. The system uses a Python-based scraper, processes data through an LLM to extract priority skills, and stores everything in Google Sheets for tracking and visualization.

2\. Technical Stack

Language: Python 3.10+

Scraping Framework: Scrapling (specifically using DynamicFetcher for JS-heavy sites).

Database: Google Sheets via gspread and pandas.\[1]\[2]

AI Engine: OpenAI (GPT-4o) or Anthropic (Claude 3.5 Sonnet) via API.

Automation: Local cron job (Linux/Mac) or Task Scheduler (Windows).

3\. Module Specifications

Module A: Data Collection (The Scraper)

Fixed Keyword Fetching: The script shall iterate through a Configuration sheet to fetch keywords (e.g., "AI Engineer", "LLM Developer").

Source Handling:

Target sites: JobStreet, MyCareersFuture, etc.

Must use Scrapling's anti-bot bypass features to avoid IP blocks.

Data Schema: For every posting, the system must collect:

Job ID (Generated hash of Title + Company).

Source URL, Job Title, Company Name.

Salary Range (Keep as "N/A" or empty if not listed).

Full Job Description (JD).

Date Scraped.

Excel/CSV Import: A standalone function to import job data from a local file to handle manual data entry or scraper failures.

Module B: Processing \& AI Insights (The Intelligence)

LLM Integration: Send the Job Description and Title to an LLM.

Skill Extraction: The LLM must return a structured JSON response containing:

Hard Skills: (e.g., Python, PyTorch).

Soft Skills: (e.g., Stakeholder Management).

Seniority Level: (Junior, Mid, Senior, Lead).

Prioritization Logic:

Frequency: Count how many times a skill appears across all active postings.

Seniority/Pay Weight: The LLM shall assign a "Market Weight" (1-10) to each skill based on how often it appears in high-salary or senior-level roles.

Module C: Data Storage \& Maintenance (Google Sheets)\[1]

Relational Structure:

Sheet 1: Postings (Master list of jobs).

Sheet 2: Skills\_Breakdown (Linked to Postings via Job ID; lists skills found per job).

Sheet 3: Market\_Trends (Aggregated view: Skill Name | Frequency | Avg. Salary | Priority Score).

Sheet 4: Logs (Timestamp | Run Status | Jobs Found | Errors).

Sheet 5: Config (Target Keywords | Source URLs | AI Prompt Version).

Data Purging: Every run, the script will check the Date Scraped column and delete rows older than 6 months to stay within Google Sheet limits.

4\. Key Logic \& Constraints

Deduplication Logic\[3]

Rule: If Company Name (normalized) + Job Title (normalized) already exists in the Postings sheet, the system shall skip the entry.

Normalization: Convert to lowercase and strip special characters (e.g., "OpenAI Pte. Ltd." becomes "openai").

Daily Automation

Frequency: Triggered once every 24 hours.

Error Handling: If a scrape fails, the system must log the error in the Logs sheet and continue to the next keyword rather than crashing.

5\. Success Criteria

The system can successfully scrape 50+ jobs in a single run without being blocked.

The Market\_Trends sheet correctly identifies the top 5 most "valuable" skills based on the AI's frequency + pay analysis.

The deduplication successfully identifies the same job across two different platforms (JobStreet and MyCareersFuture).

