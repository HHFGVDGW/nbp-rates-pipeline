from datetime import date

import pytest
from conftest import make_table

from nbp.storage import read_raw, write_raw
from nbp.validate import validate_tables

DAY = date(2025, 12, 22)


def broken(change):
    table = make_table(DAY)
    change(table)
    return [table]


def test_accepts_correct_table():
    validate_tables([make_table(DAY)])


@pytest.mark.parametrize(
    "change",
    [
        lambda t: t["rates"][0].update(mid=None),
        lambda t: t["rates"][0].update(mid=-1),
        lambda t: t["rates"][0].update(code="usd"),
        lambda t: t["rates"][0].update(nowe_pole=1),
        lambda t: t["rates"].append(t["rates"][0]),
        lambda t: t.update(rates=[]),
        lambda t: t.pop("effectiveDate"),
    ],
    ids=["null", "ujemny", "kod", "nowe pole", "duplikat", "pusta tabela", "brak daty"],
)
def test_rejects_bad_data(change):
    with pytest.raises(ValueError):
        validate_tables(broken(change))


def test_rejects_two_tables_for_one_day():
    with pytest.raises(ValueError):
        validate_tables([make_table(DAY), make_table(DAY)])


def test_raw_files_are_written_once(tmp_path):
    tables = [make_table(DAY)]
    assert write_raw(tables, tmp_path) == 1
    assert write_raw(tables, tmp_path) == 0
    assert read_raw(tmp_path) == tables
