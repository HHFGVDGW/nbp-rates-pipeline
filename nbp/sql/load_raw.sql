INSERT INTO raw.nbp_tables AS target (effective_date, table_no, payload)
SELECT (t ->> 'effectiveDate')::date, t ->> 'no', t
FROM jsonb_array_elements(%(tables)s::jsonb) AS t
ON CONFLICT (effective_date) DO UPDATE
SET table_no  = excluded.table_no,
    payload   = excluded.payload,
    loaded_at = now()
WHERE target.payload IS DISTINCT FROM excluded.payload
