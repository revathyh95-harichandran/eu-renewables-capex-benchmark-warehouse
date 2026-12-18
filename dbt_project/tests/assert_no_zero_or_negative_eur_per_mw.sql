-- Fails if any cost is zero, negative or missing after conversion to EUR/MW.
select
    record_id,
    record_type,
    eur_per_mw_real,
    eur_per_mw_nominal
from {{ ref('int_costs_real_eur') }}
where
    eur_per_mw_real is null
    or eur_per_mw_real <= 0
    or eur_per_mw_nominal <= 0
    or (record_type = 'quote' and (
        modules_eur_per_mw_real <= 0
        or inverters_eur_per_mw_real <= 0
        or mounting_bos_eur_per_mw_real <= 0
        or grid_connection_eur_per_mw_real <= 0
        or epc_margin_eur_per_mw_real <= 0
    ))
