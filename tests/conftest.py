import json
import os
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

RATES = [("dolar amerykański", "USD", 3.5904), ("euro", "EUR", 4.2115), ("forint (Węgry)", "HUF", 0.01088)]


def make_table(day: date, bump: float = 0.0) -> dict:
    return {
        "table": "A",
        "no": f"{day.timetuple().tm_yday:03d}/A/NBP/{day.year}",
        "effectiveDate": day.isoformat(),
        "rates": [{"currency": n, "code": c, "mid": round(m * (1 + bump), 6)} for n, c, m in RATES],
    }


def weekdays(start: date, end: date) -> list[date]:
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return [d for d in days if d.weekday() < 5]


class FakeNbp(BaseHTTPRequestHandler):
    def do_GET(self):
        server = self.server
        server.requests.append(self.path)
        if server.failures:
            return self.reply(server.failures.pop(0), b"")
        start, end = map(date.fromisoformat, self.path.strip("/").split("/")[-2:])
        if (end - start).days + 1 > 93:
            return self.reply(400, b"Przekroczony limit")
        tables = [make_table(d) for d in weekdays(start, end)]
        if not tables:
            return self.reply(404, b"Brak danych")
        self.reply(200, json.dumps(tables).encode())

    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def api():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeNbp)
    server.requests, server.failures = [], []
    server.url = f"http://127.0.0.1:{server.server_port}/tables/A"
    Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def db_url():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("ustaw TEST_DATABASE_URL, żeby uruchomić testy bazy")
    return url


@pytest.fixture
def db(db_url):
    import psycopg

    from nbp.pipeline import init_db

    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS raw, core, marts, meta CASCADE")
        init_db(db_url)
        yield conn
