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

    sub.add_parser("export-prompt", help="Export pending jobs as LLM prompt files to exports/")

    import_analysis_cmd = sub.add_parser("import-analysis", help="Import LLM response file into Sheets")
    import_analysis_cmd.add_argument("file", help="Path to saved LLM response (.txt or .md)")

    learn_prompt_cmd = sub.add_parser(
        "learn-prompt",
        help="Generate a learning roadmap prompt for a skill (paste into ChatGPT/Claude.ai)",
    )
    learn_prompt_cmd.add_argument("skill", help="Skill name, e.g. 'Python'")

    args = parser.parse_args()

    from job_analyser.config import load_config
    from job_analyser.sheets.client import SheetsClient

    config = load_config()
    sheets = SheetsClient(config.apps_script_url)

    if args.command == "scrape":
        from job_analyser.pipeline import run_phase1
        result = run_phase1(config, sheets)
        print(f"Scraped {result['jobs_found']} new jobs.")
        if result["errors"]:
            print(f"Errors: {result['errors']}")

    elif args.command == "process":
        from job_analyser.pipeline import run_phase2
        try:
            result = run_phase2(config, sheets)
            if result["trends_updated"]:
                print(f"Processed {result['processed']} new jobs, market trends updated.")
            else:
                print(f"Processed {result['processed']} new jobs.")
        except KeyboardInterrupt:
            print("\nInterrupted. Progress saved to Sheets.")

    elif args.command == "full":
        from job_analyser.pipeline import run_full
        try:
            run_full(config)
            print("Full pipeline complete.")
        except KeyboardInterrupt:
            print("\nInterrupted. Progress saved to Sheets.")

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

    elif args.command == "export-prompt":
        from pathlib import Path
        from job_analyser.exporter import export_skills_prompts, export_weights_prompt
        skills_files = export_skills_prompts(sheets, output_dir=Path("exports"))
        if skills_files:
            print(f"Exported {len(skills_files)} skills prompt file(s):")
            for f in skills_files:
                print(f"  {f}")
        else:
            print("No pending jobs to export.")
        weights_file = export_weights_prompt(sheets, output_dir=Path("exports"))
        if weights_file:
            print(f"Exported weights prompt: {weights_file}")
        else:
            print("No skills data yet — run import-analysis on skills responses first.")

    elif args.command == "import-analysis":
        from job_analyser.importer_analysis import import_analysis_file
        result = import_analysis_file(args.file, sheets)
        if result["type"] == "skills":
            print(f"Skills imported: {result['rows_written']} skill rows written, "
                  f"{result['postings_marked']} postings marked processed.")
        elif result["type"] == "weights":
            print(f"Market Trends updated: {result['rows_written']} skills ranked.")
        else:
            print("File was empty — nothing written.")

    elif args.command == "learn-prompt":
        import pandas as pd
        from pathlib import Path
        from job_analyser.exporter import export_learn_prompt
        trends_df = sheets.read_sheet("Market_Trends")
        path = export_learn_prompt(args.skill, trends_df, output_dir=Path("prompts"))
        if path is None:
            if trends_df.empty or "skill_name" not in trends_df.columns or "priority_score" not in trends_df.columns:
                print("No market trends data yet. Run 'python cli.py process' first.")
            else:
                scores = pd.to_numeric(trends_df["priority_score"], errors="coerce")
                top10 = trends_df.assign(priority_score=scores).nlargest(10, "priority_score")["skill_name"].tolist()
                print(f"Skill '{args.skill}' not found in Market_Trends.")
                print("Top skills by priority score:")
                for s in top10:
                    print(f"  - {s}")
        else:
            print(f"Learning prompt written to: {path}")


if __name__ == "__main__":
    main()
