-- Clean the quote sheet text into proper numbers and dates.
-- German decimal commas ("1326,25") become dots before casting.
-- Units and technology names are fixed later, in int_costs_real_eur.
{% set price_columns = ['modules', 'inverters', 'mounting_bos', 'grid_connection', 'epc_margin', 'total'] %}

select
    trim(quote_id) as quote_id,
    trim(site_name) as site_name,
    trim(contractor) as contractor,
    trim(technology) as technology_spelling,
    lower(trim(technology)) as technology_raw,
    cast(quote_date as date) as quote_date,
    year(cast(quote_date as date)) as quote_year,
    cast(replace(trim(capacity_mw), ',', '.') as double) as capacity_mw,
    trim(price_unit) as price_unit,
    {% for col in price_columns %}
        cast(replace(trim(price_{{ col }}), ',', '.') as double)
            as price_{{ col }},
    {% endfor %}
    trim(is_planted_overprice) = '1' as is_planted_overprice,
    run_date
from {{ source('raw', 'quotes') }}
