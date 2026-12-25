from datetime import date

import pytest
import requests

from nbp.extract import fetch_tables, make_session, split_range


def test_split_range_covers_every_day_once():
    chunks = list(split_range(date(2025, 1, 1), date(2025, 12, 31)))
    assert chunks[0][0] == date(2025, 1, 1) and chunks[-1][1] == date(2025, 12, 31)
    assert all((e - s).days + 1 <= 93 for s, e in chunks)
    assert all((b[0] - a[1]).days == 1 for a, b in zip(chunks, chunks[1:]))


def test_long_range_uses_many_requests(api):
    tables = fetch_tables(date(2025, 1, 1), date(2025, 12, 31), make_session(backoff=0), api.url)
    assert len(api.requests) == 4
    assert len(tables) == 261


def test_weekend_returns_nothing(api):
    assert fetch_tables(date(2025, 12, 20), date(2025, 12, 21), make_session(backoff=0), api.url) == []


def test_retries_after_server_errors(api):
    api.failures = [503, 429]
    assert len(fetch_tables(date(2025, 12, 22), date(2025, 12, 23), make_session(backoff=0), api.url)) == 2
    assert len(api.requests) == 3


def test_gives_up_when_api_is_down(api):
    api.failures = [500] * 10
    with pytest.raises(requests.exceptions.RetryError):
        fetch_tables(date(2025, 12, 22), date(2025, 12, 22), make_session(retries=2, backoff=0), api.url)


def test_client_error_is_not_retried(api):
    api.failures = [400]
    with pytest.raises(requests.HTTPError):
        fetch_tables(date(2025, 12, 22), date(2025, 12, 22), make_session(backoff=0), api.url)
    assert len(api.requests) == 1
