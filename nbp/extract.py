import logging
from collections.abc import Iterator
from datetime import date, timedelta

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from nbp.config import API_URL, MAX_DAYS_PER_REQUEST

log = logging.getLogger(__name__)


def make_session(retries: int = 5, backoff: float = 1.0) -> requests.Session:
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session = requests.Session()
    session.headers["Accept"] = "application/json"
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    return session


def split_range(start: date, end: date, size: int = MAX_DAYS_PER_REQUEST) -> Iterator[tuple[date, date]]:
    while start <= end:
        chunk_end = min(start + timedelta(days=size - 1), end)
        yield start, chunk_end
        start = chunk_end + timedelta(days=1)


def fetch_tables(
    start: date, end: date, session: requests.Session | None = None, url: str = API_URL
) -> list[dict]:
    session = session or make_session()
    tables = []
    for chunk_start, chunk_end in split_range(start, end):
        response = session.get(f"{url}/{chunk_start}/{chunk_end}/", timeout=(5, 30))
        if response.status_code == 404:
            log.info("%s - %s: brak publikacji", chunk_start, chunk_end)
            continue
        response.raise_for_status()
        chunk = response.json()
        log.info("%s - %s: %d tabel", chunk_start, chunk_end, len(chunk))
        tables += chunk
    return tables
