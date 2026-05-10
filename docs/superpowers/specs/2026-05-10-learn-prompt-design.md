# Design: `learn-prompt` CLI Command + Process Message Fix

**Date:** 2026-05-10
**Status:** Approved

---

## Overview

Two changes:

1. **`learn-prompt` command** — generates a structured markdown prompt file for a named skill, intended to be pasted into ChatGPT or Claude.ai to get a personalised learning roadmap.
2. **Process message fix** — the `process` command currently prints "Processed 0 jobs." even when it successfully updated Market_Trends; make the message accurately reflect both the skill extraction count and the market trends refresh.

---

## Feature 1: `learn-prompt` command

### CLI interface

```
python cli.py learn-prompt "Python"
```

- Argument: skill name (string, required)
- Case-insensitive match against the `skill_name` column in `Market_Trends`
- Output: writes `prompts/learn_<normalised_skill>.md`
  - Normalisation: lowercase, spaces → underscores (e.g. `"Machine Learning"` → `learn_machine_learning.md`)
- On success: prints the file path
- On failure (skill not found): prints an error and lists the top 10 skills by `priority_score` from Market_Trends so the user knows valid options

### Implementation location

Inline in `cli.py` as a new `elif args.command == "learn-prompt":` block. No new module needed — the logic is a single function (validate skill, write file).

### Prompt file structure

The generated markdown file contains a prompt ready to paste into any web LLM interface. It instructs the AI to respond with:

1. **Why this skill matters** — a brief (2–3 sentence) explanation of the skill's role in the industry
2. **Learning roadmap** — phased plan from complete beginner to job-ready:
   - Phase 1: Foundations (concepts, syntax, environment setup)
   - Phase 2: Core competency (key libraries, patterns, real-world usage)
   - Phase 3: Advanced topics (performance, best practices, ecosystem)
3. **Resources per phase** — free and paid options (official docs, courses, books, YouTube)
4. **Capstone project** — one concrete project idea that demonstrates job-ready competency
5. **Interview prep** — the top 5–10 topics/questions commonly tested for this skill

### Prompt template (in code)

```python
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
```

### `prompts/` directory

Created automatically on first use (same pattern as `exports/`). Add `prompts/` to `.gitignore` so generated files are never committed.

---

## Feature 2: Process message fix

### Current behaviour

```
Processed 0 jobs.
```

This prints even when Market_Trends was successfully updated with hundreds of weighted skills. The counter only reflects the skill-extraction phase, not the market trends refresh.

### New behaviour

```python
# pipeline.py: run_phase2 returns both counts
return {"processed": processed, "trends_updated": bool(aggregated)}

# cli.py: print a message that reflects both
if result["trends_updated"]:
    print(f"Processed {result['processed']} new jobs, market trends updated.")
else:
    print(f"Processed {result['processed']} new jobs.")
```

---

## Files changed

| File | Change |
|---|---|
| `cli.py` | Add `learn-prompt` subcommand; fix process message |
| `job_analyser/pipeline.py` | Return `trends_updated` bool from `run_phase2` |

---

## Testing

- `learn-prompt` with a valid skill name → file written, path printed
- `learn-prompt` with an unknown skill name → error + top-10 list printed, no file written
- `learn-prompt` with mixed case (e.g. `"python"`) → matches `"Python"` in sheet
- `process` with pending jobs → "Processed N new jobs, market trends updated."
- `process` with no pending jobs but existing skills → "Processed 0 new jobs, market trends updated."
- `process` with no pending jobs and no skills → "Processed 0 new jobs."
