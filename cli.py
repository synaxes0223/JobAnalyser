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
