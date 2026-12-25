from dataclasses import dataclass
from datetime import date

from nbp.config import MAX_AGE_DAYS, MAX_DAILY_CHANGE_PCT


@dataclass
class Result:
    name: str
    severity: str
    failed_rows: int


CHECKS = [
    (
        "duplikaty",
        "error",
        """
        SELECT count(*) FROM (
            SELECT 1 FROM core.exchange_rates
            GROUP BY effective_date, currency_code HAVING count(*) > 1
        ) AS d
        """,
    ),
    (
        "puste_lub_niedodatnie_kursy",
        "error",
        """
        SELECT count(*) FROM core.exchange_rates
        WHERE mid IS NULL OR mid <= 0 OR currency_name IS NULL
        """,
    ),
    (
        "liczba_kursow_inna_niz_w_zrodle",
        "error",
        """
        SELECT count(*) FROM raw.nbp_tables AS r
        WHERE jsonb_array_length(r.payload -> 'rates') <> (
            SELECT count(*) FROM core.exchange_rates AS c
            WHERE c.effective_date = r.effective_date
        )
        """,
    ),
    (
        "nieaktualne_dane",
        "error",
        """
        SELECT CASE WHEN max(effective_date) >= %(as_of)s::date - %(max_age)s::int
                    THEN 0 ELSE 1 END
        FROM core.exchange_rates
        """,
    ),
    (
        "zmiana_listy_walut",
        "warning",
        """
        WITH days AS (
            SELECT effective_date, dense_rank() OVER (ORDER BY effective_date DESC) AS n
            FROM raw.nbp_tables
        )
        SELECT count(*) FROM (
            SELECT currency_code FROM core.exchange_rates JOIN days USING (effective_date)
            WHERE n <= 2
            GROUP BY currency_code
            HAVING count(*) < (SELECT count(*) FROM days WHERE n <= 2)
        ) AS changed
        """,
    ),
    (
        "duza_zmiana_dzienna",
        "warning",
        """
        SELECT count(*) FROM marts.daily_rates
        WHERE effective_date BETWEEN %(date_from)s::date AND %(date_to)s::date
          AND abs(change_pct) > %(max_change)s::numeric
        """,
    ),
]


def run_checks(conn, date_from: date, date_to: date) -> list[Result]:
    params = {
        "as_of": date_to,
        "date_from": date_from,
        "date_to": date_to,
        "max_age": MAX_AGE_DAYS,
        "max_change": MAX_DAILY_CHANGE_PCT,
    }
    results = []
    for name, severity, sql in CHECKS:
        used = {k: v for k, v in params.items() if f"%({k})s" in sql}
        results.append(Result(name, severity, conn.execute(sql, used).fetchone()[0]))
    return results
