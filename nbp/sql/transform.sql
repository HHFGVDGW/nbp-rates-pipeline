INSERT INTO core.exchange_rates AS target (effective_date, currency_code, currency_name, mid)
SELECT
    r.effective_date,
    rate ->> 'code',
    rate ->> 'currency',
    (rate ->> 'mid')::numeric
FROM raw.nbp_tables AS r
CROSS JOIN LATERAL jsonb_array_elements(r.payload -> 'rates') AS rate
WHERE r.effective_date BETWEEN %(date_from)s::date AND %(date_to)s::date
ON CONFLICT (effective_date, currency_code) DO UPDATE
SET currency_name = excluded.currency_name,
    mid           = excluded.mid,
    updated_at    = now()
WHERE (target.currency_name, target.mid) IS DISTINCT FROM (excluded.currency_name, excluded.mid)
RETURNING (xmax = 0) AS inserted
