DELETE FROM core.exchange_rates AS c
USING raw.nbp_tables AS r
WHERE r.effective_date = c.effective_date
  AND c.effective_date BETWEEN %(date_from)s::date AND %(date_to)s::date
  AND NOT EXISTS (
      SELECT 1 FROM jsonb_array_elements(r.payload -> 'rates') AS rate
      WHERE rate ->> 'code' = c.currency_code
  )
