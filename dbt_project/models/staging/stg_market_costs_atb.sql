-- NREL ATB benchmark points (US market), one row per technology detail and year.
-- Values stay in their original unit (2022 USD per kW) at this step.
select
    'NREL ATB' as source,
    'United States' as region,
    techdetail,
    lower(trim(technology_raw)) as technology_raw,
    cast(cost_year as integer) as cost_year,
    cast(value_usd_per_kw as double) as usd_per_kw,
    cast(price_year as integer) as price_year,
    cast(null as integer) as source_page
from {{ source('raw', 'atb_capex') }}
