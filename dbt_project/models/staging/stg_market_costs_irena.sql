-- IRENA benchmark points, one row per technology, region and year.
-- Values stay in their original unit (2024 USD per kW) at this step.
select
    'IRENA' as source,
    region,
    cast(null as varchar) as techdetail,
    lower(trim(technology_raw)) as technology_raw,
    cast(cost_year as integer) as cost_year,
    cast(value_usd_per_kw as double) as usd_per_kw,
    cast(price_year as integer) as price_year,
    cast(source_page as integer) as source_page
from {{ source('raw', 'irena_costs') }}
