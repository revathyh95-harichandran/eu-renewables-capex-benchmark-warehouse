-- One row per quote: real EUR/MW, the benchmark median for the same
-- technology and the nearest benchmark year, the gap in %, the overpriced
-- flag and the cost block that sits furthest above its benchmark share.
{{ config(materialized='external', location=var('export_dir') ~ '/mart_quote_vs_benchmark.csv', format='csv') }}

with quotes as (
    select * from {{ ref('int_costs_real_eur') }}
    where record_type = 'quote'
),

quote_details as (
    select distinct on (quote_id)
        quote_id,
        site_name,
        contractor,
        technology_spelling,
        price_unit,
        quote_date
    from {{ ref('stg_quotes') }}
    order by quote_id
),

benchmark as (
    select
        technology,
        cost_year,
        round(median(eur_per_mw_real), 0) as median_eur_per_mw_real
    from {{ ref('int_costs_real_eur') }}
    where record_type = 'benchmark'
    group by technology, cost_year
),

-- Same technology, nearest benchmark year (the earlier year wins a tie).
matched as (
    select
        q.*,
        b.cost_year as benchmark_year,
        b.median_eur_per_mw_real as benchmark_median_eur_per_mw
    from quotes as q
    inner join benchmark as b on q.technology = b.technology
    qualify row_number() over (
        partition by q.record_id
        order by abs(b.cost_year - q.cost_year), b.cost_year
    ) = 1
),

shares as (
    select * from {{ ref('cost_block_shares') }}
),

-- Long form: one row per quote and cost block, to find the biggest driver.
block_gaps as (
    select
        m.record_id as quote_id,
        s.cost_block,
        case s.cost_block
            when 'modules' then m.modules_eur_per_mw_real
            when 'inverters' then m.inverters_eur_per_mw_real
            when 'mounting_bos' then m.mounting_bos_eur_per_mw_real
            when 'grid_connection' then m.grid_connection_eur_per_mw_real
            when 'epc_margin' then m.epc_margin_eur_per_mw_real
        end - m.benchmark_median_eur_per_mw * s.share as gap_eur_per_mw
    from matched as m
    inner join shares as s on m.technology = s.technology
),

biggest_block as (
    select
        quote_id,
        arg_max(cost_block, gap_eur_per_mw) as biggest_block,
        max(gap_eur_per_mw) as biggest_block_gap_eur_per_mw
    from block_gaps
    group by quote_id
)

select
    m.record_id as quote_id,
    d.site_name,
    d.contractor,
    d.technology_spelling,
    m.technology,
    d.quote_date,
    m.cost_year as quote_year,
    m.capacity_mw,
    d.price_unit,
    round(m.eur_per_mw_nominal, 0) as quote_eur_per_mw_nominal,
    round(m.eur_per_mw_real, 0) as quote_eur_per_mw_real,
    m.benchmark_year,
    m.benchmark_median_eur_per_mw,
    round((m.eur_per_mw_real / m.benchmark_median_eur_per_mw - 1) * 100, 2)
        as gap_pct,
    (m.eur_per_mw_real / m.benchmark_median_eur_per_mw - 1) * 100
    > {{ var('flag_threshold_pct') }} as is_flagged,
    case
        when bb.biggest_block_gap_eur_per_mw > 0 then bb.biggest_block else
            'none'
    end as biggest_block_above_benchmark,
    round(greatest(bb.biggest_block_gap_eur_per_mw, 0), 0)
        as biggest_block_gap_eur_per_mw,
    round(m.modules_eur_per_mw_real, 0) as modules_eur_per_mw_real,
    round(m.inverters_eur_per_mw_real, 0) as inverters_eur_per_mw_real,
    round(m.mounting_bos_eur_per_mw_real, 0) as mounting_bos_eur_per_mw_real,
    round(m.grid_connection_eur_per_mw_real, 0)
        as grid_connection_eur_per_mw_real,
    round(m.epc_margin_eur_per_mw_real, 0) as epc_margin_eur_per_mw_real,
    m.is_planted_overprice,
    {{ var('flag_threshold_pct') }} as flag_threshold_pct
from matched as m
inner join quote_details as d on m.record_id = d.quote_id
inner join biggest_block as bb on m.record_id = bb.quote_id
order by m.record_id
