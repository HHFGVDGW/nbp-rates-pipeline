CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS meta;

CREATE TABLE IF NOT EXISTS raw.nbp_tables (
    effective_date date PRIMARY KEY,
    table_no       text NOT NULL UNIQUE,
    payload        jsonb NOT NULL,
    loaded_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core.exchange_rates (
    effective_date date NOT NULL REFERENCES raw.nbp_tables,
    currency_code  char(3) NOT NULL,
    currency_name  text NOT NULL,
    mid            numeric(18, 8) NOT NULL CHECK (mid > 0),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (effective_date, currency_code)
);

CREATE TABLE IF NOT EXISTS meta.pipeline_runs (
    run_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    date_from     date,
    date_to       date,
    started_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz,
    status        text NOT NULL DEFAULT 'running',
    rows_inserted integer,
    rows_updated  integer,
    error         text
);

CREATE TABLE IF NOT EXISTS meta.quality_results (
    run_id      bigint NOT NULL REFERENCES meta.pipeline_runs,
    check_name  text NOT NULL,
    severity    text NOT NULL,
    failed_rows integer NOT NULL,
    PRIMARY KEY (run_id, check_name)
);

CREATE OR REPLACE VIEW marts.daily_rates AS
SELECT
    effective_date,
    currency_code,
    currency_name,
    mid,
    round(100 * (mid / lag(mid) OVER by_day - 1), 2)                  AS change_pct,
    round(avg(mid) OVER (by_day ROWS BETWEEN 29 PRECEDING AND CURRENT ROW), 6) AS avg_30
FROM core.exchange_rates
WINDOW by_day AS (PARTITION BY currency_code ORDER BY effective_date);
