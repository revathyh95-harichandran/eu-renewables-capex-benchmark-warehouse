-- Long view of the quote mart: one row per quote and cost block.
-- Gap is shown in EUR/MW and in % of the benchmark total price, so the
-- block gaps of one quote add up to its total gap %.
{{ config(materialized='external', location=var('export_dir') ~ '/mart_quote_block_gaps.csv', format='csv') }}

with quotes as (
    select * from {{ ref('mart_quote_vs_benchmark') }}
),

shares as (
    select * from {{ ref('cost_block_shares') }}
)

select
    q.quote_id,
    q.technology,
    q.quote_year,
    q.is_flagged,
    s.cost_block,
    q.quote_id || '-' || s.cost_block as quote_block_key,
    case s.cost_block
        when 'modules' then q.modules_eur_per_mw_real
        when 'inverters' then q.inverters_eur_per_mw_real
        when 'mounting_bos' then q.mounting_bos_eur_per_mw_real
        when 'grid_connection' then q.grid_connection_eur_per_mw_real
        when 'epc_margin' then q.epc_margin_eur_per_mw_real
    end as quote_block_eur_per_mw,
    round(q.benchmark_median_eur_per_mw * s.share, 0)
        as benchmark_block_eur_per_mw,
    round(
        case s.cost_block
            when 'modules' then q.modules_eur_per_mw_real
            when 'inverters' then q.inverters_eur_per_mw_real
            when 'mounting_bos' then q.mounting_bos_eur_per_mw_real
            when 'grid_connection' then q.grid_connection_eur_per_mw_real
            when 'epc_margin' then q.epc_margin_eur_per_mw_real
        end - q.benchmark_median_eur_per_mw * s.share, 0
    ) as gap_eur_per_mw,
    round(
        (case s.cost_block
            when 'modules' then q.modules_eur_per_mw_real
            when 'inverters' then q.inverters_eur_per_mw_real
            when 'mounting_bos' then q.mounting_bos_eur_per_mw_real
            when 'grid_connection' then q.grid_connection_eur_per_mw_real
            when 'epc_margin' then q.epc_margin_eur_per_mw_real
        end - q.benchmark_median_eur_per_mw * s.share)
        / q.benchmark_median_eur_per_mw
        * 100,
        2
    ) as gap_pct_of_benchmark
from quotes as q
inner join shares as s on q.technology = s.technology
order by quote_block_key
