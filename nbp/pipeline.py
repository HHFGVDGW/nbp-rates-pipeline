import json
import logging
from datetime import date

import psycopg

from nbp.config import DATABASE_URL, SQL_DIR
from nbp.quality import Result, run_checks
from nbp.validate import validate_tables

log = logging.getLogger(__name__)


class QualityError(Exception):
    pass


def read_sql(name: str) -> str:
    return (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")


def init_db(url: str = DATABASE_URL) -> None:
    with psycopg.connect(url) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute(read_sql("schema"))


def load(tables: list[dict], date_from: date, date_to: date, url: str = DATABASE_URL) -> dict:
    """Ładuje dane w jednej transakcji: albo zapisuje się wszystko, albo nic."""
    with psycopg.connect(url, autocommit=True) as log_conn:
        run_id = log_conn.execute(
            "INSERT INTO meta.pipeline_runs (date_from, date_to) VALUES (%s, %s) RETURNING run_id",
            (date_from, date_to),
        ).fetchone()[0]
        results: list[Result] = []
        try:
            validate_tables(tables)
            with psycopg.connect(url) as conn:
                conn.execute("SELECT pg_advisory_xact_lock(1)")
                conn.execute(read_sql("load_raw"), {"tables": json.dumps(tables)})
                window = {"date_from": date_from, "date_to": date_to}
                conn.execute(read_sql("delete_missing"), window)
                rows = conn.execute(read_sql("transform"), window).fetchall()
                inserted = sum(1 for (is_new,) in rows if is_new)
                updated = len(rows) - inserted

                results = run_checks(conn, date_from, date_to)
                failed = [r.name for r in results if r.severity == "error" and r.failed_rows]
                if failed:
                    raise QualityError(f"nie przeszły testy: {', '.join(failed)}")
        except Exception as exc:
            save_results(log_conn, run_id, results)
            log_conn.execute(
                "UPDATE meta.pipeline_runs SET status = 'failed', finished_at = now(), error = %s"
                " WHERE run_id = %s",
                (str(exc)[:2000], run_id),
            )
            raise

        save_results(log_conn, run_id, results)
        log_conn.execute(
            "UPDATE meta.pipeline_runs SET status = 'success', finished_at = now(),"
            " rows_inserted = %s, rows_updated = %s WHERE run_id = %s",
            (inserted, updated, run_id),
        )
    return {"run_id": run_id, "inserted": inserted, "updated": updated, "checks": results}


def save_results(conn, run_id: int, results: list[Result]) -> None:
    for r in results:
        conn.execute(
            "INSERT INTO meta.quality_results (run_id, check_name, severity, failed_rows)"
            " VALUES (%s, %s, %s, %s)",
            (run_id, r.name, r.severity, r.failed_rows),
        )
