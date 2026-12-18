-- One row per year: German capital goods price index and the USD/EUR rate.
-- The index turns money of any year into money of the price year;
-- the rate turns US dollars into euros.
select
    cast(p.year as integer) as year,
    cast(p.ppi_index as double) as ppi_index,
    cast(f.usd_per_eur as double) as usd_per_eur
from {{ source('raw', 'price_index') }} as p
inner join {{ source('raw', 'fx_rates') }} as f
    on cast(p.year as integer) = cast(f.year as integer)
