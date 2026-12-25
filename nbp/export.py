import csv
from pathlib import Path

import psycopg

from nbp.config import DATABASE_URL, MARTS_DIR

LATEST = """
SELECT effective_date, currency_code, currency_name, trim_scale(mid), change_pct, trim_scale(avg_30)
FROM marts.daily_rates
WHERE effective_date = (SELECT max(effective_date) FROM core.exchange_rates)
ORDER BY currency_code
"""
HEADER = ["data", "waluta", "nazwa", "kurs_pln", "zmiana_proc", "srednia_30_notowan"]


def export_latest(out_dir: Path = MARTS_DIR, url: str = DATABASE_URL) -> Path:
    with psycopg.connect(url) as conn:
        rows = conn.execute(LATEST).fetchall()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "latest_rates.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path
