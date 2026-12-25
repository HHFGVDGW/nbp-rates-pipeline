import argparse
import logging
import os
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from nbp.config import LOOKBACK_DAYS
from nbp.export import export_latest
from nbp.extract import fetch_tables
from nbp.pipeline import init_db, load
from nbp.storage import read_raw, write_raw

log = logging.getLogger("nbp")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="nbp")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="pobierz kursy z API i załaduj do bazy")
    run.add_argument("--start", type=date.fromisoformat)
    run.add_argument("--end", type=date.fromisoformat)
    commands.add_parser("rebuild", help="odtwórz bazę z plików data/raw")
    return parser.parse_args(argv)


def report(result: dict) -> None:
    lines = [f"Nowe kursy: {result['inserted']}, zmienione: {result['updated']}", ""]
    lines += ["| Test | Poziom | Błędne wiersze |", "|---|---|---|"]
    lines += [f"| {c.name} | {c.severity} | {c.failed_rows} |" for c in result["checks"]]
    text = "\n".join(lines) + "\n"
    print(text)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    init_db()

    if args.command == "rebuild":
        tables = read_raw()
        if not tables:
            log.info("Brak plików w data/raw, nie ma czego odtwarzać")
            return 0
        start = date.fromisoformat(tables[0]["effectiveDate"])
        end = date.fromisoformat(tables[-1]["effectiveDate"])
    else:
        end = args.end or datetime.now(ZoneInfo("Europe/Warsaw")).date()
        start = args.start or end - timedelta(days=LOOKBACK_DAYS)
        if start > end:
            log.error("Data początkowa jest późniejsza niż końcowa")
            return 2
        tables = fetch_tables(start, end)

    result = load(tables, start, end)
    if args.command == "run":
        log.info("Zapisane pliki: %d", write_raw(tables))
    export_latest()
    report(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
