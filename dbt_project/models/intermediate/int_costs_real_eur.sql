-- One table with every cost in the same unit and the same money:
-- EUR per MW in euros of the price year (real EUR).
--   * benchmark rows: IRENA and NREL ATB points
--   * quote rows: the synthetic EPC quotes, with their cost blocks
-- Steps: map technology names, convert units to EUR/MW, convert USD to EUR,
-- index to the price year with the German price index, remove duplicates.

with index_by_year as (
    select * from {{ ref('stg_price_index') }}
),

base_year as (
    select ppi_index as base_ppi
    from index_by_year
    where year = {{ var('price_year') }}
),

tech_map as (
    select * from {{ ref('technology_map') }}
),

-- Benchmark points from both public sources.
market as (
    select * from {{ ref('stg_market_costs_irena') }}
    union all
    select * from {{ ref('stg_market_costs_atb') }}
),

market_eur as (
    select
        m.source,
        coalesce(m.techdetail, m.region) as detail,
        t.technology,
        m.cost_year,
        -- USD/kW -> EUR/MW at the rate of the price year of the source,
        -- then index that year's euros up to price-year euros.
        m.usd_per_kw
        * 1000
        / fx.usd_per_eur
        * b.base_ppi
        / fx.ppi_index as eur_per_mw_real
    from market as m
    inner join tech_map as t on m.technology_raw = t.technology_raw
    inner join index_by_year as fx on m.price_year = fx.year
    cross join base_year as b
    where
        m.cost_year between {{ var('start_year') }} and {{ var('price_year') }}
),

-- ATB repeats the same CAPEX for several resource classes; keep one point per value.
market_points as (
    select
        source,
        technology,
        cost_year,
        eur_per_mw_real,
        min(detail) as detail
    from market_eur
    group by source, technology, cost_year, eur_per_mw_real
),

benchmark_rows as (
    select
        'benchmark' as record_type,
        source
        || ' | '
        || technology
        || ' | '
        || cast(cost_year as varchar)
        || ' | '
        || detail as record_id,
        source,
        technology,
        cost_year,
        cast(null as double) as capacity_mw,
        p.eur_per_mw_real * i.ppi_index / b.base_ppi as eur_per_mw_nominal,
        p.eur_per_mw_real,
        cast(null as double) as modules_eur_per_mw_real,
        cast(null as double) as inverters_eur_per_mw_real,
        cast(null as double) as mounting_bos_eur_per_mw_real,
        cast(null as double) as grid_connection_eur_per_mw_real,
        cast(null as double) as epc_margin_eur_per_mw_real,
        cast(null as boolean) as is_planted_overprice
    from market_points as p
    inner join index_by_year as i on p.cost_year = i.year
    cross join base_year as b
),

-- Quotes: drop rows that were pasted twice (same quote_id).
quotes_deduped as (
    select *
    from {{ ref('stg_quotes') }}
    qualify row_number() over (partition by quote_id order by run_date) = 1
),

quotes_eur as (
    select
        q.*,
        t.technology,
        -- Factor that turns the quoted unit into EUR per MW.
        case q.price_unit
            when 'EUR/kW' then 1000.0
            when 'EUR/MW' then 1.0
            when 'kEUR' then 1000.0 / q.capacity_mw
        end as to_eur_per_mw,
        -- Factor that turns quote-year euros into price-year euros.
        b.base_ppi / i.ppi_index as to_real
    from quotes_deduped as q
    inner join tech_map as t on q.technology_raw = t.technology_raw
    inner join index_by_year as i on q.quote_year = i.year
    cross join base_year as b
),

quote_rows as (
    select
        'quote' as record_type,
        quote_id as record_id,
        'Synthetic quote' as source,
        technology,
        quote_year as cost_year,
        capacity_mw,
        price_total * to_eur_per_mw as eur_per_mw_nominal,
        price_total * to_eur_per_mw * to_real as eur_per_mw_real,
        price_modules * to_eur_per_mw * to_real as modules_eur_per_mw_real,
        price_inverters * to_eur_per_mw * to_real as inverters_eur_per_mw_real,
        price_mounting_bos
        * to_eur_per_mw
        * to_real as mounting_bos_eur_per_mw_real,
        price_grid_connection
        * to_eur_per_mw
        * to_real as grid_connection_eur_per_mw_real,
        price_epc_margin
        * to_eur_per_mw
        * to_real as epc_margin_eur_per_mw_real,
        is_planted_overprice
    from quotes_eur
)

select * from benchmark_rows
union all
select * from quote_rows
