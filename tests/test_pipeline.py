from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from conftest import make_table, weekdays

from nbp.export import export_latest
from nbp.pipeline import QualityError, load

START, END = date(2025, 12, 15), date(2025, 12, 23)


def snapshot(db):
    return db.execute(
        "SELECT effective_date, currency_code, mid, updated_at FROM core.exchange_rates ORDER BY 1, 2"
    ).fetchall()


@pytest.fixture
def tables():
    return [make_table(d) for d in weekdays(START, END)]


def test_second_run_changes_nothing(db, db_url, tables):
    first = load(tables, START, END, db_url)
    before = snapshot(db)
    second = load(tables, START, END, db_url)
    assert (first["inserted"], first["updated"]) == (21, 0)
    assert (second["inserted"], second["updated"]) == (0, 0)
    assert snapshot(db) == before


def test_overlapping_windows_add_only_new_days(db, db_url, tables):
    load(tables[:5], START, date(2025, 12, 19), db_url)
    result = load(tables[3:], date(2025, 12, 18), END, db_url)
    assert result["inserted"] == 6
    assert len(snapshot(db)) == 21


def test_correction_updates_only_changed_rows(db, db_url, tables):
    load(tables, START, END, db_url)
    tables[-1]["rates"][0]["mid"] = 3.6
    result = load(tables, START, END, db_url)
    assert (result["inserted"], result["updated"]) == (0, 1)


def test_currency_withdrawn_from_table_is_removed(db, db_url, tables):
    load(tables, START, END, db_url)
    tables[-1]["rates"].pop()
    load(tables, START, END, db_url)
    assert len(snapshot(db)) == 20


def test_parallel_runs_do_not_duplicate(db, db_url, tables):
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: load(tables, START, END, db_url), range(4)))
    assert sum(r["inserted"] for r in results) == 21
    assert len(snapshot(db)) == 21


def test_failed_check_rolls_back(db, db_url, tables):
    with pytest.raises(QualityError, match="nieaktualne_dane"):
        load(tables, START, date(2026, 1, 15), db_url)
    assert snapshot(db) == []
    assert db.execute("SELECT status FROM meta.pipeline_runs").fetchall() == [("failed",)]
    failed = "SELECT check_name FROM meta.quality_results WHERE failed_rows > 0"
    assert db.execute(failed).fetchall() == [("nieaktualne_dane",)]


def test_invalid_data_is_logged_and_not_loaded(db, db_url, tables):
    tables[0]["rates"][0]["mid"] = None
    with pytest.raises(ValueError):
        load(tables, START, END, db_url)
    assert snapshot(db) == []
    assert db.execute("SELECT status FROM meta.pipeline_runs").fetchall() == [("failed",)]


def test_warnings_do_not_stop_the_load(db, db_url):
    days = weekdays(START, END)
    tables = [make_table(d) for d in days[:-1]] + [make_table(days[-1], bump=0.2)]
    tables[-1]["rates"].pop()
    checks = {c.name: c.failed_rows for c in load(tables, START, END, db_url)["checks"]}
    assert checks["duza_zmiana_dzienna"] == 2
    assert checks["zmiana_listy_walut"] == 1


def test_export(db, db_url, tables, tmp_path):
    load(tables, START, END, db_url)
    lines = export_latest(tmp_path, db_url).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4
    assert lines[1] == "2025-12-23,EUR,euro,4.2115,0.00,4.2115"
